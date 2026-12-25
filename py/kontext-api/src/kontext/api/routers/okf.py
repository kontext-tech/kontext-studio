"""Open Knowledge Format (OKF v0.3) concept curation endpoints.

Exposes a project's curated OKF concepts for read (list/get/search), write
(create/update/delete/verify), and portable bundle export/import. Curated
concepts are the durable home for business context (metric definitions, join
semantics, golden queries) that agents reference. Writes update both the
durable ``.okf`` store and its disposable knowledge-index projection.

Provenance is server-owned: content edits are stamped with
``generated: {by: human:<actor>, at: now}`` and verification is an explicit
``POST .../verify`` action that appends a ``verified`` event.
"""

from __future__ import annotations

import io
import logging
import tarfile
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from kontext.auth import ProjectPermissions
from kontext.catalog.knowledge_service import (
    coerce_concept,
    stamp_human_edit,
    stamp_human_verification,
)
from kontext.common.protocols import IKnowledgeServiceProtocol
from kontext.okf import (
    OkfBundle,
    OkfConceptStore,
    is_valid_concept_id,
    load_bundle,
    validate_bundle,
    validate_concept_id,
    write_bundle,
)
from kontext.schema import OkfConcept

from ..dependencies import (
    PROJECT_ID_QUERY,
    AuthContext,
    create_auth_dependency,
)
from ..services.runtime import build_authorized_runtime_provider
from ..transport_adapters import build_query_access_context

logger = logging.getLogger(__name__)

router = APIRouter()

#: Module-level singleton for the file upload default (avoids B008).
UPLOAD_FILE = File(...)

CATALOG_READ_AUTH = create_auth_dependency(required_permissions=[ProjectPermissions.READ])
CATALOG_WRITE_AUTH = create_auth_dependency(required_permissions=[ProjectPermissions.UPDATE])


async def _service(auth_context: AuthContext[Any]) -> IKnowledgeServiceProtocol:
    """Resolve the project's knowledge service through the canonical composition.

    OKF curation never dispatches background runs, so the authorized provider
    is built without a queue client. Storage paths and the knowledge index are
    resolved through the provider (project-scoped), never from request headers.
    """
    runtime_provider = build_authorized_runtime_provider(
        project_id=str(auth_context.project_id),
        access_context=build_query_access_context(auth_context),
        queue_client=None,
    )
    service = runtime_provider.get_knowledge_service()
    if service is None:
        raise RuntimeError("The OKF knowledge service is unavailable in this runtime.")
    return service


def _actor_label(auth_context: AuthContext[Any]) -> str:
    """Return the acting identity for provenance, in the auth layer's label form."""
    try:
        return auth_context.actor_label
    except Exception:
        return "process:kontext"


@router.get("/concepts", operation_id="ListOkfConcepts")
async def list_okf_concepts(
    project_id: PROJECT_ID_QUERY,
    auth_context: AuthContext[Any] = CATALOG_READ_AUTH,
) -> list[OkfConcept]:
    """List all curated OKF concepts in the project."""
    service = await _service(auth_context)
    return await service.list_concepts()


@router.get("/warnings", operation_id="ListOkfStoreWarnings")
async def list_okf_store_warnings(
    project_id: PROJECT_ID_QUERY,
    auth_context: AuthContext[Any] = CATALOG_READ_AUTH,
) -> dict[str, Any]:
    """Report files in the durable store that could not be loaded as concepts."""
    service = await _service(auth_context)
    _concepts, warnings = await service.list_concepts_with_warnings()
    return {"projectId": str(project_id), "warnings": warnings}


@router.get("/concepts/search", operation_id="SearchOkfConcepts")
async def search_okf_concepts(
    project_id: PROJECT_ID_QUERY,
    query: str,
    limit: int = 10,
    auth_context: AuthContext[Any] = CATALOG_READ_AUTH,
) -> list[OkfConcept]:
    """Semantic + lexical search over curated OKF concepts.

    Returns what an agent sees: current, fresh, non-superseded concepts.
    """
    service = await _service(auth_context)
    return await service.search_concepts(query, limit=limit)


@router.post("/concepts/{concept_id:path}/verify", operation_id="VerifyOkfConcept")
async def verify_okf_concept(
    project_id: PROJECT_ID_QUERY,
    concept_id: str,
    stale_after: str | None = Query(
        None,
        alias="staleAfter",
        description="Optional new ISO 8601 review date for the concept",
    ),
    auth_context: AuthContext[Any] = CATALOG_WRITE_AUTH,
) -> OkfConcept:
    """Record a human verification event, optionally refreshing ``stale_after``.

    Promotes a draft to ``stable``. Verification is recorded as
    ``{by: human:<actor>, at: now}`` regardless of what the client sends.
    """
    _validate_id(concept_id)
    service = await _service(auth_context)
    existing = await service.get_concept(concept_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"OKF concept '{concept_id}' not found")
    try:
        verified = stamp_human_verification(
            existing,
            actor=_actor_label(auth_context),
            stale_after=stale_after,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await service.upsert_concept(coerce_concept(verified))


@router.get("/concepts/{concept_id:path}", operation_id="GetOkfConcept")
async def get_okf_concept(
    project_id: PROJECT_ID_QUERY,
    concept_id: str,
    auth_context: AuthContext[Any] = CATALOG_READ_AUTH,
) -> OkfConcept:
    """Fetch a single curated OKF concept by id."""
    service = await _service(auth_context)
    concept = await service.get_concept(concept_id)
    if concept is None:
        raise HTTPException(status_code=404, detail=f"OKF concept '{concept_id}' not found")
    return concept


@router.put("/concepts/{concept_id:path}", operation_id="UpsertOkfConcept")
async def upsert_okf_concept(
    project_id: PROJECT_ID_QUERY,
    concept_id: str,
    concept: OkfConcept,
    auth_context: AuthContext[Any] = CATALOG_WRITE_AUTH,
) -> OkfConcept:
    """Create or replace a curated OKF concept, refreshing the knowledge index.

    The server stamps human provenance on content changes and preserves the
    verification history; clients cannot write arbitrary ``verified`` events.
    """
    _validate_id(concept_id)
    payload = concept.model_copy(update={"id": concept_id})
    service = await _service(auth_context)
    existing = await service.get_concept(concept_id)
    stamped = stamp_human_edit(existing, payload, actor=_actor_label(auth_context))
    return await service.upsert_concept(coerce_concept(stamped))


@router.delete("/concepts/{concept_id:path}", operation_id="DeleteOkfConcept")
async def delete_okf_concept(
    project_id: PROJECT_ID_QUERY,
    concept_id: str,
    auth_context: AuthContext[Any] = CATALOG_WRITE_AUTH,
) -> dict[str, Any]:
    """Delete a curated OKF concept and its knowledge-index projection."""
    _validate_id(concept_id)
    service = await _service(auth_context)
    deleted = await service.delete_concept(concept_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"OKF concept '{concept_id}' not found")
    return {"projectId": str(project_id), "conceptId": concept_id, "deleted": True}


@router.get("/export", operation_id="ExportOkfBundle")
async def export_okf_bundle(
    project_id: PROJECT_ID_QUERY,
    auth_context: AuthContext[Any] = CATALOG_READ_AUTH,
) -> StreamingResponse:
    """Export the project's durable OKF concepts as a downloadable bundle."""
    store = OkfConceptStore.for_project(str(project_id))
    loaded = store.load()
    metadata = dict(loaded.metadata)
    project = auth_context.project
    if project is not None and getattr(project, "project_name", None):
        metadata.setdefault("title", str(project.project_name))
    metadata.setdefault("description", "Curated OKF knowledge exported from Kontext.")
    bundle = OkfBundle(name=str(project_id), concepts=loaded.to_list(), metadata=metadata)

    # Write to a temp dir, then stream a tar.gz of it so we never hold the full
    # archive in memory for large corpora.
    with tempfile.TemporaryDirectory(prefix="kontext-okf-export-") as tmp:
        bundle_dir = Path(tmp) / "bundle"
        write_bundle(bundle, bundle_dir)
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
            tar.add(bundle_dir, arcname="bundle")
        buffer.seek(0)

    download_name = f"okf-bundle-{project_id}.tar.gz"
    return StreamingResponse(
        buffer,
        media_type="application/gzip",
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )


@router.post("/import", status_code=200, operation_id="ImportOkfBundle")
async def import_okf_bundle(
    project_id: PROJECT_ID_QUERY,
    file: UploadFile = UPLOAD_FILE,
    dry_run: bool = Query(
        False,
        alias="dryRun",
        description="Only report what would be imported; do not write concepts",
    ),
    auth_context: AuthContext[Any] = CATALOG_WRITE_AUTH,
) -> dict[str, Any]:
    """Import an OKF bundle (``.tar.gz``) into the project's durable OKF store.

    With ``dryRun`` the bundle is parsed and classified (new vs replaced
    concept ids) without writing, so a UI can preview an import before
    overwriting existing concepts.
    """
    if not file.filename or not file.filename.endswith(".tar.gz"):
        raise HTTPException(status_code=400, detail="Upload must be a .tar.gz bundle")

    payload = await file.read()
    try:
        buffer = io.BytesIO(payload)
        with (
            tarfile.open(fileobj=buffer, mode="r:gz") as tar,
            tempfile.TemporaryDirectory(prefix="kontext-okf-import-") as tmp,
        ):
            tar.extractall(tmp, filter="data")
            bundle_dir = Path(tmp) / "bundle"
            if not bundle_dir.is_dir():
                # Allow bundles that were not wrapped in a ``bundle/`` dir.
                bundle_dir = Path(tmp)
            bundle = load_bundle(bundle_dir)
            conformance = validate_bundle(bundle_dir)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("OKF import failed for project %s: %s", project_id, exc)
        detail = f"Invalid OKF bundle: {exc}"
        raise HTTPException(status_code=400, detail=detail) from exc

    warnings: list[str] = list(bundle.warnings)
    warnings.extend(f"{issue.path}: {issue.message}" for issue in conformance.issues)

    concepts: list[OkfConcept] = []
    for concept in bundle:
        concept_id = concept.id or ""
        if not is_valid_concept_id(concept_id):
            warnings.append(f"skipped concept with invalid id {concept_id!r}")
            continue
        concepts.append(concept)

    service = await _service(auth_context)
    existing = await service.list_concepts()
    existing_ids = {concept.id for concept in existing if concept.id}
    new_ids = [c.id or "" for c in concepts if (c.id or "") not in existing_ids]
    replaced_ids = [c.id or "" for c in concepts if (c.id or "") in existing_ids]

    if not dry_run:
        await service.upsert_concepts([coerce_concept(concept) for concept in concepts])
        _persist_bundle_metadata(str(project_id), bundle.metadata)

    return {
        "projectId": str(project_id),
        "dryRun": dry_run,
        "importedConceptCount": len(concepts),
        "conformanceWarnings": warnings,
        "conceptIds": [concept.id for concept in concepts],
        "newConceptIds": new_ids,
        "replacedConceptIds": replaced_ids,
    }


def _validate_id(concept_id: str) -> None:
    try:
        validate_concept_id(concept_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _persist_bundle_metadata(project_id: str, metadata: dict[str, Any]) -> None:
    """Keep accepted bundle-root metadata (title, description, license) in the store."""
    accepted = {
        key: value
        for key, value in metadata.items()
        if key in {"title", "description", "license"} and isinstance(value, str) and value.strip()
    }
    if not accepted:
        return
    store = OkfConceptStore.for_project(project_id)
    loaded = store.load()
    merged = {**loaded.metadata, **accepted}
    if merged == loaded.metadata:
        return
    loaded.metadata = merged
    write_bundle(loaded, store.path)
