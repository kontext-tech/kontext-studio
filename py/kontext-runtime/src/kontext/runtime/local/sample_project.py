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
import urllib.request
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
DEFAULT_RELEASE_BASE_URL = "https://github.com/kontext-tech/kontext-studio/releases/latest/download"
_BUNDLED_SAMPLE = (
    Path(__file__).resolve().parent / "sample_data" / "synthetic-banking-test-smoke.duckdb.gz"
)
_SAMPLE_NOTEBOOK_TITLE = "Synthetic Banking Test Dataset overview"
_SAMPLE_README = "Synthetic Banking Test Dataset.md"
_SAMPLE_CONCEPT_VERIFIED_AT = datetime(2026, 12, 30, tzinfo=UTC)


def dataset_storage_path(profile: str = "smoke") -> Path:
    storage_root = Path(get_file_storage_path()).expanduser().resolve()
    return storage_root / "datasets" / SAMPLE_DATASET_PREFIX / profile / "banking.duckdb"


def _sample_dataset_source(dataset_path: Path | None = None) -> Path | None:
    if dataset_path is not None:
        return dataset_path
    override = os.getenv(SAMPLE_DATASET_ENV)
    if override:
        return Path(override).expanduser()
    if _BUNDLED_SAMPLE.is_file():
        return _BUNDLED_SAMPLE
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
                        "This project contains a small, deterministic synthetic Australian "
                        "banking dataset for exploration and agent evaluation. "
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


async def _create_catalog_connection(project_id: str, owner_id: str, database_path: Path) -> str:
    service = CatalogManagementService(project_id)
    existing = await service.list_connections()
    for connection in existing:
        if connection.display_name == SAMPLE_DISPLAY_NAME:
            return str(connection.id)
    request = CatalogConnectionRequest(
        provider_kind=CatalogSourceKind.DUCKDBEXTERNAL,
        connection_kind=CatalogConnectionKind.EXTERNAL,
        display_name=SAMPLE_DISPLAY_NAME,
        description="Bundled synthetic banking test dataset (DuckDB).",
        enabled=True,
        source_category=CatalogSourceCategory.SQL,
        auth_type=CatalogConnectionAuthType.NONE,
        execution_mode=CatalogExecutionMode.DUCKDBFEDERATED,
        config=CatalogConnectionConfig(
            database_path=str(database_path),
            default_namespace="main",
        ),
    )
    connection = await service.create_connection(request, owner_id=owner_id)
    sync_status = await service.sync_connection(str(connection.id))
    if sync_status.status != "succeeded":
        logger.warning(
            "Initial catalog sync for sample project finished with status %s: %s",
            sync_status.status,
            sync_status.error_message,
        )
    return str(connection.id)


async def _seed_files(project_id: UUID, owner_id: UUID) -> None:
    storage = get_storage_provider()
    data_service = FileDataService(project_id)
    readme = (
        b"# Synthetic Banking Test Dataset\n\n"
        b"This sample project contains a small synthetic Australian banking test "
        b"dataset for testing and evaluation. It is not real bank data.\n\n"
        b"Open the **Synthetic Banking Test Dataset overview** notebook from the "
        b"Notebooks view to run the guided SQL example.\n"
    )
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
    force: bool = False,
    profile_id: str | None = None,
) -> dict[str, Any] | None:
    """Create the first-run sample project once per installation/profile.

    The marker is recorded after successful seeding so deleting the sample
    project does not recreate it on every launch. ``force`` is intended for an
    explicit restore action and reuses/creates the sample project.
    """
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

    source = _sample_dataset_source(dataset_path)
    if source is None or not source.is_file():
        logger.info(
            "No bundled synthetic banking test dataset is available; skipping sample project."
        )
        return None

    project_id = _ensure_sample_project(profile)
    destination = dataset_storage_path()
    if force or not destination.is_file():
        _install_sample_dataset(source, destination)

    async def seed() -> str:
        connection_id = await _create_catalog_connection(project_id, str(profile.id), destination)
        await _seed_files(UUID(project_id), UUID(str(profile.id)))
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


def download_dataset(
    profile: str = "standard",
    *,
    version: str | None = None,
    base_url: str | None = None,
    destination: Path | None = None,
) -> dict[str, Any]:
    """Download and verify a published ``smoke`` or ``standard`` artifact.

    Chunks are byte ranges of a single gzip stream; they are concatenated,
    verified against the manifest, decompressed, and verified again before the
    destination path is replaced atomically.
    """
    resolved_base = base_url or os.getenv(DATASET_BASE_URL_ENV)
    if not resolved_base:
        if version:
            resolved_base = (
                "https://github.com/kontext-tech/kontext-studio/releases/download/"
                f"v{version.lstrip('v')}"
            )
        else:
            resolved_base = DEFAULT_RELEASE_BASE_URL
    base = resolved_base.rstrip("/") + "/"
    manifest_name = f"{SAMPLE_DATASET_PREFIX}-{profile}.manifest.json"
    manifest = json.loads(_fetch_bytes(urljoin(base, manifest_name)).decode("utf-8"))
    if manifest.get("artifact") != SAMPLE_DATASET_PREFIX or manifest.get("profile") != profile:
        raise ValueError("Downloaded dataset manifest does not match the requested profile")

    destination = (destination or dataset_storage_path(profile)).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    compressed_path = destination.with_suffix(".duckdb.gz.tmp")
    database_temp = destination.with_suffix(".duckdb.tmp")
    try:
        compressed_digest = hashlib.sha256()
        compressed_size = 0
        with compressed_path.open("wb") as output:
            for chunk in manifest["chunks"]:
                chunk_digest = hashlib.sha256()
                chunk_size = 0
                with urllib.request.urlopen(
                    urljoin(base, str(chunk["name"])), timeout=300
                ) as response:
                    for block in iter(lambda: response.read(1024 * 1024), b""):
                        output.write(block)
                        chunk_digest.update(block)
                        compressed_digest.update(block)
                        chunk_size += len(block)
                        compressed_size += len(block)
                if chunk_size != int(chunk["size"]):
                    raise ValueError(f"chunk size mismatch for {chunk['name']}")
                if chunk_digest.hexdigest() != chunk["sha256"]:
                    raise ValueError(f"chunk checksum mismatch for {chunk['name']}")
        if compressed_size != int(manifest["compressed_size"]):
            raise ValueError("compressed artifact size mismatch")
        if compressed_digest.hexdigest() != manifest["compressed_sha256"]:
            raise ValueError("compressed artifact checksum mismatch")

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
    finally:
        compressed_path.unlink(missing_ok=True)
        database_temp.unlink(missing_ok=True)
    return {"path": destination, "manifest": manifest}
