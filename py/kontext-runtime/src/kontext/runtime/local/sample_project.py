"""First-run sample project seeding and optional dataset downloads.

The installed distribution bundles a compressed ``smoke`` database. Local
startup seeds one sample project per installation/profile from that bundle;
the larger ``standard`` artifact is an explicit download from the published
GitHub release assets.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import gzip
import hashlib
import json
import logging
import os
import shutil
import tempfile
import threading
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from uuid import UUID, uuid5

from kontext.account import UserProfile, is_default_local_profile, read_profile
from kontext.catalog import CatalogManagementService
from kontext.common import NotFoundError
from kontext.common.utils.file_storage import (
    NOTEBOOK_PROJECT_FILE_PREFIX,
    get_file_storage_path,
)
from kontext.data import FileDataService
from kontext.okf import (
    OkfAttestation,
    OkfConcept,
    OkfConceptStore,
    OkfProvenanceActor,
)
from kontext.project.local import (
    LOCAL_PROJECT_ACCESS_LEVEL,
    create_project_service,
    get_project_by_code_service,
)
from kontext.runtime.local.config import get_local_data_dir
from kontext.schema import (
    AccessLevel,
    CatalogConnectionAuthType,
    CatalogConnectionConfig,
    CatalogConnectionKind,
    CatalogConnectionRequest,
    CatalogExecutionMode,
    CatalogSourceCategory,
    CatalogSourceKind,
    CreateProjectRequest,
    FileFormatType,
    HeaderBlock,
    HeaderBlockData,
    NotebookBlock,
    NotebookDocument,
    NotebookDocumentMetadata,
    ParagraphBlock,
    ParagraphBlockData,
    SqlBlock,
    SqlBlockData,
)
from kontext.storage import get_storage_provider

logger = logging.getLogger(__name__)

SAMPLE_PROJECT_CODE = "synthetic-banking-test"
SAMPLE_PROJECT_NAME = "Synthetic Banking Test Dataset sample"
SAMPLE_PROJECT_DESCRIPTION = (
    "Read-only sample project with the deterministic synthetic banking test dataset."
)
SAMPLE_TEMPLATE_VERSION = "1"
SAMPLE_DISPLAY_NAME = "Synthetic Banking Test Dataset"
SAMPLE_DATASET_PREFIX = "synthetic-banking-test"
SAMPLE_DATASET_ENV = "KONTEXT_SAMPLE_DATASET_PATH"
DATASET_BASE_URL_ENV = "KONTEXT_DATASET_BASE_URL"
DATASET_VERSION = "1.0.0"
DATASET_SCHEMA_VERSION = "1.0.0"
DATASET_RELEASE_TAG_PREFIX = "banking-test-data-v"
DATASET_RELEASE_TAG = f"{DATASET_RELEASE_TAG_PREFIX}{DATASET_VERSION}"
SUPPORTED_DATASET_PROFILES = ("smoke", "standard")
ACTIVE_DOWNLOAD_STATES = ("manifest", "downloading", "verifying")
DEFAULT_RELEASE_BASE_URL = (
    f"https://github.com/kontext-tech/kontext-studio/releases/download/{DATASET_RELEASE_TAG}"
)
_BUNDLED_SAMPLE = (
    Path(__file__).resolve().parent / "sample_data" / "synthetic-banking-test-smoke.duckdb.gz"
)
_SAMPLE_NOTEBOOK_TITLE = "Synthetic Banking Test Dataset overview"
_SAMPLE_README = "Synthetic Banking Test Dataset.md"
_SAMPLE_CONCEPT_VERIFIED_AT = datetime(2026, 12, 30, tzinfo=UTC)

ProgressCallback = Callable[[str, int, int | None], None]


@dataclass
class _DownloadState:
    state: str = "downloading"
    downloaded_bytes: int = 0
    total_bytes: int | None = None
    error: str | None = None


_download_states: dict[str, _DownloadState] = {}
_download_lock = threading.Lock()


def dataset_storage_path(profile: str = "smoke") -> Path:
    storage_root = Path(get_file_storage_path()).expanduser().resolve()
    return storage_root / "datasets" / SAMPLE_DATASET_PREFIX / profile / "banking.duckdb"


def dataset_manifest_path(profile: str = "smoke") -> Path:
    return dataset_storage_path(profile).with_suffix(".manifest.json")


def _write_dataset_manifest_path(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    try:
        temporary.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _write_dataset_manifest(profile: str, manifest: dict[str, Any]) -> None:
    _write_dataset_manifest_path(dataset_manifest_path(profile), manifest)


def _read_dataset_manifest(profile: str) -> dict[str, Any] | None:
    path = dataset_manifest_path(profile)
    if not path.is_file():
        return None
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return manifest if isinstance(manifest, dict) else None


def _normalize_dataset_version(version: str | None) -> str:
    normalized = (version or DATASET_VERSION).strip()
    if normalized.startswith(DATASET_RELEASE_TAG_PREFIX):
        normalized = normalized[len(DATASET_RELEASE_TAG_PREFIX) :]
    return normalized.lstrip("v") or DATASET_VERSION


def dataset_release_base_url(version: str | None = None) -> str:
    resolved_version = _normalize_dataset_version(version)
    return (
        "https://github.com/kontext-tech/kontext-studio/releases/download/"
        f"{DATASET_RELEASE_TAG_PREFIX}{resolved_version}"
    )


def _sample_dataset_source(dataset_path: Path | None = None) -> Path | None:
    if dataset_path is not None:
        return dataset_path
    override = os.getenv(SAMPLE_DATASET_ENV)
    if override:
        return Path(override).expanduser()
    if _BUNDLED_SAMPLE.is_file():
        return _BUNDLED_SAMPLE
    return None


def _sample_dataset_plan(
    dataset_path: Path | None = None,
    dataset_profile: str | None = None,
) -> tuple[Path, str, Path | None] | None:
    """Choose the dataset for the sample project.

    Returns ``(source_path, profile, install_destination)``. A destination means
    the source is copied into managed storage; ``None`` means an already
    installed profile is used in place. An explicit ``dataset_profile`` never
    falls back to another profile.
    """
    if dataset_profile is not None and dataset_profile not in SUPPORTED_DATASET_PROFILES:
        raise ValueError(f"Unsupported dataset profile: {dataset_profile}")
    if dataset_path is not None:
        if not dataset_path.is_file():
            return None
        profile = dataset_profile or dataset_path.parent.name
        if profile not in SUPPORTED_DATASET_PROFILES:
            profile = "smoke"
        return dataset_path, profile, dataset_storage_path(profile)
    if dataset_profile is not None:
        if dataset_profile == "smoke":
            bundled = _sample_dataset_source()
            if bundled is not None and bundled.is_file():
                return bundled, "smoke", dataset_storage_path("smoke")
        installed = dataset_storage_path(dataset_profile)
        if installed.is_file():
            return installed, dataset_profile, None
        return None
    bundled = _sample_dataset_source()
    if bundled is not None and bundled.is_file():
        return bundled, "smoke", dataset_storage_path("smoke")
    for profile in ("smoke", "standard"):
        installed = dataset_storage_path(profile)
        if installed.is_file():
            return installed, profile, None
    return None


def _sample_marker_path(profile_id: str) -> Path:
    return get_local_data_dir() / "sample_projects" / f"{SAMPLE_PROJECT_CODE}-{profile_id}.json"


def _install_sample_dataset(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp"
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as output:
            if source.suffix == ".gz":
                with gzip.open(source, "rb") as compressed:
                    shutil.copyfileobj(compressed, output, length=1024 * 1024)
            else:
                with source.open("rb") as plain:
                    shutil.copyfileobj(plain, output, length=1024 * 1024)
        os.replace(temp_path, destination)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def _run_async(coroutine):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coroutine)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coroutine).result()


def _sample_attestation() -> OkfAttestation:
    return OkfAttestation(
        verified=[OkfProvenanceActor(by="system:sample-project", at=_SAMPLE_CONCEPT_VERIFIED_AT)]
    )


def _sample_concepts() -> list[OkfConcept]:
    return [
        OkfConcept(
            id="entities/customer",
            type="Entity",
            title="Customer",
            description="A personal or organisation customer in the synthetic banking test dataset.",
            tags=["synthetic-banking-test", "entity"],
            status="stable",
            body=(
                "`customer` links a `party` to account relationships, addresses, and "
                "transactions. Personal customers have a `person` row; organisations "
                "have an `organisation` row. Use `account_party_role` to find holders."
            ),
            attestation=_sample_attestation(),
        ),
        OkfConcept(
            id="entities/account",
            type="Entity",
            title="Account",
            description="A deposit, card, loan, term deposit, or overdraft account.",
            tags=["synthetic-banking-test", "entity"],
            status="stable",
            body=(
                "`account` is the customer-facing product account. Subtype tables "
                "(`deposit_account`, `loan_account`, `credit_card_account`, "
                "`term_deposit`) hold product-specific terms. `product` maps accounts "
                "to CDR-style categories."
            ),
            attestation=_sample_attestation(),
        ),
        OkfConcept(
            id="metrics/available-balance",
            type="Metric",
            title="Available balance",
            description="Funds available to the customer after pending holds.",
            tags=["synthetic-banking-test", "metric"],
            status="stable",
            body=(
                "Use `account_balance_daily.available_balance_cents` at the required "
                "balance date. Closing balance is a posted ledger snapshot; available "
                "balance subtracts `pending_hold_cents` and respects credit limits."
            ),
            attestation=_sample_attestation(),
        ),
    ]


def _sample_notebook() -> NotebookDocument:
    namespace = uuid5(UUID("00000000-0000-0000-0000-000000000000"), _SAMPLE_NOTEBOOK_TITLE)
    timestamp = 1798675200000
    blocks = [
        NotebookBlock(
            HeaderBlock(
                id=str(uuid5(namespace, "header")),
                data=HeaderBlockData(text="Synthetic Banking Test Dataset", level=2),
            )
        ),
        NotebookBlock(
            ParagraphBlock(
                id=str(uuid5(namespace, "intro")),
                data=ParagraphBlockData(
                    text=(
                        "This project contains a deterministic synthetic Australian banking "
                        "test dataset for exploration and agent evaluation. "
                        "It is not real customer data."
                    )
                ),
            )
        ),
        NotebookBlock(
            SqlBlock(
                id=str(uuid5(namespace, "account-mix")),
                data=SqlBlockData(
                    title="Account mix by product category",
                    code=(
                        "SELECT p.category, COUNT(*) AS account_count\n"
                        "FROM account a\n"
                        "JOIN product p ON p.product_id = a.product_id\n"
                        "GROUP BY p.category\n"
                        "ORDER BY account_count DESC"
                    ),
                    show_results=True,
                ),
            )
        ),
        NotebookBlock(
            ParagraphBlock(
                id=str(uuid5(namespace, "questions")),
                data=ParagraphBlockData(
                    text=(
                        "Try asking: How many customers have a credit card? "
                        "What is the total transaction amount by type? "
                        "Which accounts have pending holds?"
                    )
                ),
            )
        ),
    ]
    return NotebookDocument(
        title=_SAMPLE_NOTEBOOK_TITLE,
        created=timestamp,
        modified=timestamp,
        metadata=NotebookDocumentMetadata(
            description="Guided introduction to the synthetic banking test dataset.",
            tags=["synthetic-banking-test", "sample"],
        ),
        blocks=blocks,
    )


async def _create_catalog_connection(
    project_id: str,
    owner_id: str,
    database_path: Path,
    dataset_profile: str,
) -> str:
    service = CatalogManagementService(project_id)
    request = CatalogConnectionRequest(
        provider_kind=CatalogSourceKind.DUCKDBEXTERNAL,
        connection_kind=CatalogConnectionKind.EXTERNAL,
        display_name=SAMPLE_DISPLAY_NAME,
        description=f"Synthetic banking test dataset ({dataset_profile} profile, DuckDB).",
        enabled=True,
        source_category=CatalogSourceCategory.SQL,
        auth_type=CatalogConnectionAuthType.NONE,
        execution_mode=CatalogExecutionMode.DUCKDBFEDERATED,
        config=CatalogConnectionConfig(
            database_path=str(database_path),
            default_namespace="main",
        ),
    )
    existing = next(
        (
            connection
            for connection in await service.list_connections()
            if connection.display_name == SAMPLE_DISPLAY_NAME
        ),
        None,
    )
    if existing is None:
        connection = await service.create_connection(request, owner_id=owner_id)
    else:
        connection = await service.update_connection(str(existing.id), request, owner_id=owner_id)
    sync_status = await service.sync_connection(str(connection.id))
    if sync_status.status != "succeeded":
        logger.warning(
            "Initial catalog sync for sample project finished with status %s: %s",
            sync_status.status,
            sync_status.error_message,
        )
    return str(connection.id)


async def _seed_files(project_id: UUID, owner_id: UUID, dataset_profile: str) -> None:
    storage = get_storage_provider()
    data_service = FileDataService(project_id)
    readme = (
        "# Synthetic Banking Test Dataset\n\n"
        f"This sample project contains the deterministic synthetic Australian banking "
        f"test dataset ({dataset_profile} profile) for testing and evaluation. "
        "It is not real bank data.\n\n"
        "Open the **Synthetic Banking Test Dataset overview** notebook from the "
        "Notebooks view to run the guided SQL example.\n"
    ).encode()
    readme_name = _SAMPLE_README
    if not await data_service.file_exists_async(project_id, readme_name):
        uploaded = await storage.upload_file(
            project_id=str(project_id),
            filename=readme_name,
            content=readme,
            content_type="text/markdown",
        )
        await data_service.create_file_async(
            project_id=project_id,
            name=readme_name,
            content_type="text/markdown",
            size=len(readme),
            file_type=FileFormatType.MARKDOWN,
            uri=uploaded.uri,
            owner_id=owner_id,
        )

    notebook = _sample_notebook()
    notebook_name = f"{_SAMPLE_NOTEBOOK_TITLE}.kontext"
    if not await data_service.file_exists_async(
        project_id, notebook_name, NOTEBOOK_PROJECT_FILE_PREFIX
    ):
        notebook_bytes = notebook.model_dump_json(exclude_none=True, by_alias=True).encode()
        uploaded = await storage.upload_file(
            project_id=str(project_id),
            filename=notebook_name,
            content=notebook_bytes,
            prefix=NOTEBOOK_PROJECT_FILE_PREFIX,
            content_type="application/json",
        )
        await data_service.create_file_async(
            project_id=project_id,
            name=notebook_name,
            prefix=NOTEBOOK_PROJECT_FILE_PREFIX,
            content_type="application/json",
            size=len(notebook_bytes),
            file_type=FileFormatType.NOTEBOOK,
            uri=uploaded.uri,
            owner_id=owner_id,
        )


async def _seed_knowledge(project_id: str) -> None:
    concepts = _sample_concepts()
    store = OkfConceptStore.for_project(project_id)
    store.upsert_concepts(concepts)
    try:
        from kontext.catalog.knowledge_service import OKFKnowledgeService

        await OKFKnowledgeService(project_id).upsert_concepts(concepts)
    except Exception as exc:  # pragma: no cover - index refresh is best effort
        logger.warning("Could not refresh sample knowledge index: %s", exc)


def _ensure_sample_project(profile: UserProfile) -> str:
    try:
        return get_project_by_code_service(SAMPLE_PROJECT_CODE).id
    except NotFoundError:
        project = create_project_service(
            CreateProjectRequest(
                project_name=SAMPLE_PROJECT_NAME,
                project_code=SAMPLE_PROJECT_CODE,
                project_description=SAMPLE_PROJECT_DESCRIPTION,
                access_level=AccessLevel(LOCAL_PROJECT_ACCESS_LEVEL),
            ),
            profile,
        )
        return project.id


def seed_sample_project(
    *,
    dataset_path: Path | None = None,
    dataset_profile: str | None = None,
    force: bool = False,
    profile_id: str | None = None,
) -> dict[str, Any] | None:
    """Create the first-run sample project once per installation/profile.

    The marker is recorded after successful seeding so deleting the sample
    project does not recreate it on every launch. ``force`` is intended for an
    explicit restore action and reuses/creates the sample project. When
    ``dataset_profile`` is provided it must be an available profile.
    """
    if dataset_profile is not None and dataset_profile not in SUPPORTED_DATASET_PROFILES:
        raise ValueError(f"Unsupported dataset profile: {dataset_profile}")
    profile = read_profile()
    if profile is None:
        return None
    if is_default_local_profile(profile) and not force:
        return None
    if profile_id is not None and str(profile.id) != profile_id:
        return None

    marker_path = _sample_marker_path(str(profile.id))
    if marker_path.exists() and not force:
        return None

    plan = _sample_dataset_plan(dataset_path, dataset_profile)
    if plan is None:
        logger.info(
            "No requested or available synthetic banking test dataset is available; "
            "skipping sample project."
        )
        return None
    source, selected_profile, install_destination = plan

    project_id = _ensure_sample_project(profile)
    if install_destination is not None:
        destination = install_destination
        if force or not destination.is_file():
            _install_sample_dataset(source, destination)
        if force or not dataset_manifest_path(selected_profile).is_file():
            _write_dataset_manifest(
                selected_profile,
                {
                    "artifact": SAMPLE_DATASET_PREFIX,
                    "profile": selected_profile,
                    "dataset_version": DATASET_VERSION,
                    "schema_version": DATASET_SCHEMA_VERSION,
                    "source": "bundled",
                },
            )
    else:
        destination = source

    async def seed() -> str:
        connection_id = await _create_catalog_connection(
            project_id,
            str(profile.id),
            destination,
            selected_profile,
        )
        await _seed_files(UUID(project_id), UUID(str(profile.id)), selected_profile)
        await _seed_knowledge(project_id)
        return connection_id

    connection_id = _run_async(seed())
    marker_path.parent.mkdir(parents=True, exist_ok=True)
    marker = {
        "project_code": SAMPLE_PROJECT_CODE,
        "project_id": project_id,
        "template_version": SAMPLE_TEMPLATE_VERSION,
        "profile_id": str(profile.id),
        "catalog_connection_id": connection_id,
        "dataset_path": str(destination),
        "dataset_profile": selected_profile,
    }
    marker_path.write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")
    logger.info("Seeded sample project %s from %s", project_id, source)
    return marker


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch_bytes(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def dataset_status(profile: str = "standard") -> dict[str, Any]:
    """Return the local state of a dataset profile for the Settings UI."""
    if profile not in SUPPORTED_DATASET_PROFILES:
        raise ValueError(f"Unsupported dataset profile: {profile}")
    destination = dataset_storage_path(profile)
    installed = destination.is_file()
    size_bytes = destination.stat().st_size if installed else None
    with _download_lock:
        active = _download_states.get(profile)
        active_state = active.state if active is not None else None
        downloaded_bytes = active.downloaded_bytes if active is not None else (size_bytes or 0)
        total_bytes = active.total_bytes if active is not None else size_bytes
        error = active.error if active is not None else None

    state = (
        active_state if active_state is not None else ("ready" if installed else "not_downloaded")
    )
    installed_version = None
    if installed:
        manifest = _read_dataset_manifest(profile)
        installed_version = (
            str(manifest.get("dataset_version"))
            if manifest and manifest.get("dataset_version")
            else DATASET_VERSION
        )
    bundled = False
    if profile == "smoke":
        source = _sample_dataset_source()
        bundled = source is not None and source.is_file()
    return {
        "profile": profile,
        "state": state,
        "installed": installed,
        "bundled": bundled,
        "path": str(destination),
        "size_bytes": size_bytes,
        "downloaded_bytes": downloaded_bytes,
        "total_bytes": total_bytes,
        "error": error,
        "installed_version": installed_version,
    }


def _sample_project_dataset_profile() -> str | None:
    profile = read_profile()
    if profile is None:
        return None
    marker_path = _sample_marker_path(str(profile.id))
    if not marker_path.is_file():
        return None
    try:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    dataset_profile = marker.get("dataset_profile")
    if isinstance(dataset_profile, str) and dataset_profile in SUPPORTED_DATASET_PROFILES:
        return dataset_profile
    dataset_path = marker.get("dataset_path")
    if isinstance(dataset_path, str):
        inferred = Path(dataset_path).parent.name
        if inferred in SUPPORTED_DATASET_PROFILES:
            return inferred
    return None


def sample_data_settings() -> dict[str, Any]:
    """Return sample-project and dataset status for the Settings UI."""
    try:
        project = get_project_by_code_service(SAMPLE_PROJECT_CODE)
        project_id: str | None = project.id
        project_exists = True
    except NotFoundError:
        project_id = None
        project_exists = False
    sample_profile = _sample_project_dataset_profile() if project_exists else None
    return {
        "dataset_version": DATASET_VERSION,
        "release_tag": DATASET_RELEASE_TAG,
        "sample_project_code": SAMPLE_PROJECT_CODE,
        "sample_project_name": SAMPLE_PROJECT_NAME,
        "sample_project_id": project_id,
        "sample_project_exists": project_exists,
        "sample_project_profile": sample_profile,
        "profiles": [dataset_status("smoke"), dataset_status("standard")],
    }


def _report_progress(
    progress: ProgressCallback | None,
    stage: str,
    downloaded_bytes: int,
    total_bytes: int | None,
) -> None:
    if progress is not None:
        progress(stage, downloaded_bytes, total_bytes)


def download_dataset(
    profile: str = "standard",
    *,
    version: str | None = None,
    base_url: str | None = None,
    destination: Path | None = None,
    progress: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Download and verify a published ``smoke`` or ``standard`` artifact.

    The artifact URL is pinned to the dataset release version compatible with
    this runtime unless a base URL or version is explicitly supplied. Chunks
    are byte ranges of one gzip stream; they are concatenated, verified against
    the manifest, decompressed, and verified again before the destination path
    is replaced atomically.
    """
    resolved_version = _normalize_dataset_version(version)
    resolved_base = (
        base_url or os.getenv(DATASET_BASE_URL_ENV) or dataset_release_base_url(resolved_version)
    )
    base = resolved_base.rstrip("/") + "/"
    manifest_name = f"{SAMPLE_DATASET_PREFIX}-{profile}.manifest.json"
    _report_progress(progress, "manifest", 0, None)
    manifest = json.loads(_fetch_bytes(urljoin(base, manifest_name)).decode("utf-8"))
    if manifest.get("artifact") != SAMPLE_DATASET_PREFIX or manifest.get("profile") != profile:
        raise ValueError("Downloaded dataset manifest does not match the requested profile")
    manifest_version = str(manifest.get("dataset_version") or "")
    if manifest_version != resolved_version:
        raise ValueError(
            f"Downloaded dataset version {manifest_version or 'unknown'} does not match "
            f"expected {resolved_version}"
        )
    manifest_schema = str(manifest.get("schema_version") or "")
    if manifest_schema != DATASET_SCHEMA_VERSION:
        raise ValueError(
            f"Dataset schema version {manifest_schema or 'unknown'} is not supported "
            f"(expected {DATASET_SCHEMA_VERSION})"
        )

    destination = (destination or dataset_storage_path(profile)).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    compressed_path = destination.with_suffix(".duckdb.gz.tmp")
    database_temp = destination.with_suffix(".duckdb.tmp")
    compressed_size_expected = int(manifest["compressed_size"])
    try:
        compressed_digest = hashlib.sha256()
        compressed_size = 0
        reported_size = 0
        _report_progress(progress, "downloading", 0, compressed_size_expected)
        with compressed_path.open("wb") as output:
            for chunk in manifest["chunks"]:
                chunk_name = str(chunk["name"])
                if (
                    not chunk_name
                    or chunk_name in (".", "..")
                    or "/" in chunk_name
                    or "\\" in chunk_name
                ):
                    raise ValueError(f"Invalid dataset chunk name: {chunk_name}")
                chunk_digest = hashlib.sha256()
                chunk_size = 0
                with urllib.request.urlopen(urljoin(base, chunk_name), timeout=300) as response:
                    for block in iter(lambda: response.read(1024 * 1024), b""):
                        output.write(block)
                        chunk_digest.update(block)
                        compressed_digest.update(block)
                        chunk_size += len(block)
                        compressed_size += len(block)
                        if compressed_size - reported_size >= 4 * 1024 * 1024:
                            reported_size = compressed_size
                            _report_progress(
                                progress,
                                "downloading",
                                compressed_size,
                                compressed_size_expected,
                            )
                if chunk_size != int(chunk["size"]):
                    raise ValueError(f"chunk size mismatch for {chunk['name']}")
                if chunk_digest.hexdigest() != chunk["sha256"]:
                    raise ValueError(f"chunk checksum mismatch for {chunk['name']}")
                _report_progress(progress, "downloading", compressed_size, compressed_size_expected)
        if compressed_size != compressed_size_expected:
            raise ValueError("compressed artifact size mismatch")
        if compressed_digest.hexdigest() != manifest["compressed_sha256"]:
            raise ValueError("compressed artifact checksum mismatch")

        _report_progress(progress, "verifying", compressed_size, compressed_size_expected)
        uncompressed_digest = hashlib.sha256()
        uncompressed_size = 0
        with (
            gzip.open(compressed_path, "rb") as compressed,
            database_temp.open("wb") as output,
        ):
            for block in iter(lambda: compressed.read(1024 * 1024), b""):
                output.write(block)
                uncompressed_digest.update(block)
                uncompressed_size += len(block)
        if uncompressed_size != int(manifest["uncompressed_size"]):
            raise ValueError("uncompressed artifact size mismatch")
        if uncompressed_digest.hexdigest() != manifest["uncompressed_sha256"]:
            raise ValueError("uncompressed artifact checksum mismatch")
        os.replace(database_temp, destination)
        _write_dataset_manifest_path(destination.with_suffix(".manifest.json"), manifest)
        _report_progress(progress, "ready", uncompressed_size, uncompressed_size)
    finally:
        compressed_path.unlink(missing_ok=True)
        database_temp.unlink(missing_ok=True)
    return {"path": destination, "manifest": manifest}


def start_dataset_download(
    profile: str = "standard",
    *,
    version: str | None = None,
    base_url: str | None = None,
    destination: Path | None = None,
) -> dict[str, Any]:
    """Start a background download and return its initial status."""
    if profile not in SUPPORTED_DATASET_PROFILES:
        raise ValueError(f"Unsupported dataset profile: {profile}")
    with _download_lock:
        current = _download_states.get(profile)
        if current is not None and current.state in ACTIVE_DOWNLOAD_STATES:
            raise ValueError(f"A {profile} dataset download is already in progress")
        state = _DownloadState()
        _download_states[profile] = state

    def report(stage: str, downloaded_bytes: int, total_bytes: int | None) -> None:
        with _download_lock:
            state.state = stage
            state.downloaded_bytes = downloaded_bytes
            if total_bytes is not None:
                state.total_bytes = total_bytes

    def run() -> None:
        try:
            result = download_dataset(
                profile,
                version=version,
                base_url=base_url,
                destination=destination,
                progress=report,
            )
            total = int(result["manifest"].get("uncompressed_size") or 0)
            with _download_lock:
                state.state = "ready"
                state.downloaded_bytes = total
                state.total_bytes = total
                state.error = None
                _download_states.pop(profile, None)
        except Exception as exc:
            logger.exception("Could not download %s dataset", profile)
            with _download_lock:
                state.state = "error"
                state.error = str(exc)

    threading.Thread(
        target=run,
        name=f"dataset-download-{profile}",
        daemon=True,
    ).start()
    return dataset_status(profile)
