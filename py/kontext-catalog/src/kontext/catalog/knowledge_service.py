"""Durable OKF knowledge curation service.

This is the write/read surface for curated business context stored as OKF
concepts. It owns the ``.okf`` bundle (system of record) and projects concepts
into the disposable LanceDB ``knowledge`` scope so retrieval and agents can
find them.

The durable store holds only curation (prose, tags, and attestation) — never a
copy of catalog schema. Catalog/file details are hydrated at index time by
:class:`CatalogIndexService`, which keeps the durable layer free of anything
that would need to be synced with Iceberg.
"""

from __future__ import annotations

import asyncio
import re
import urllib.parse
from datetime import UTC, datetime

from kontext.common.protocols import AgentRuntimeStorageProviderProtocol
from kontext.common.protocols.knowledge import KnowledgeSearchReport
from kontext.okf import (
    OkfAttestation,
    OkfConcept,
    OkfConceptStore,
    OkfConceptView,
    OkfProvenanceActor,
    concept_to_index_document,
    concept_view,
    is_concept_fresh,
    is_concept_stale,
    normalize_status,
    status_kind,
    strip_derived_fields,
    validate_concept_id,
)

from .indexing.catalog_index import CatalogIndexService

#: Knowledge-index scope holding curated OKF concepts.
_KNOWLEDGE_SCOPE = "knowledge"

#: Concept status for a verified and usable concept (OKF v0.3 lifecycle).
ACTIVE_STATUS = "stable"

#: Lifecycle status for agent-authored concepts waiting for a person to review.
DRAFT_STATUS = "draft"

#: Fields whose change counts as a content edit and refreshes ``generated.at``.
#: Tags, status, and ``superseded_by`` are curation metadata: changing them
#: does not invalidate an existing verification of the content.
_CONTENT_FIELDS = ("type", "title", "description", "resource", "body")

#: Attestation fields an agent update keeps from the existing concept unless
#: the incoming concept supplies a value.
_PRESERVED_ATTESTATION_FIELDS = (
    "sources",
    "stale_after",
)

_SLUG_PATTERN = re.compile(r"[^a-z0-9]+")


class OKFKnowledgeService:
    """Curate and retrieve OKF concepts for a single project."""

    def __init__(
        self,
        project_id: str,
        *,
        runtime_provider: AgentRuntimeStorageProviderProtocol | None = None,
    ) -> None:
        self.project_id = str(project_id)
        self._index_service = CatalogIndexService(
            self.project_id,
            runtime_provider=runtime_provider,
        )

    def _store(self) -> OkfConceptStore:
        return OkfConceptStore.for_project(self.project_id)

    async def list_concepts(self) -> list[OkfConceptView]:
        concepts = await asyncio.to_thread(self._store().list_concepts)
        return [concept_view(concept) for concept in concepts]

    async def _get_concept_model(self, concept_id: str) -> OkfConcept | None:
        return await asyncio.to_thread(self._store().get_concept, concept_id)

    async def get_concept(self, concept_id: str) -> OkfConceptView | None:
        concept = await self._get_concept_model(concept_id)
        return concept_view(concept) if concept is not None else None

    async def get_current_concept(self, concept_id: str) -> OkfConceptView | None:
        """Return the concept only when it is current and fresh (agent view)."""
        concept = await self._get_concept_model(concept_id)
        if concept is None:
            return None
        metadata = concept_to_index_document(concept).metadata
        return concept_view(concept) if is_concept_fresh(metadata) else None

    async def search_concepts(self, query: str, limit: int = 10) -> list[OkfConceptView]:
        """Search the current, fresh concepts an agent sees."""
        report = await self.search_concepts_with_report(query, limit=limit)
        return report.concepts

    async def search_concepts_with_report(
        self,
        query: str,
        limit: int = 10,
    ) -> KnowledgeSearchReport:
        """Search curated knowledge and report what was excluded or replaced.

        Handles the lifecycle rules an agent cannot reason about on its own:

        * a deprecated concept with ``superseded_by`` is replaced by its
          successor (OKF §5.4) instead of being dropped silently;
        * draft, stale, deprecated-without-successor, and unknown-status hits
          are excluded and counted, so the caller can tell the user that
          knowledge exists but needs review.
        """
        hits = await self._index_service.search_knowledge(
            query=query,
            limit=max(limit * 3, limit),
            scopes=[_KNOWLEDGE_SCOPE],
            apply_trust_gate=False,
        )
        store = self._store()
        report = KnowledgeSearchReport()
        raw_concepts: list[OkfConcept] = []
        seen: set[str] = set()

        for hit in hits:
            concept = _load_hit_concept(store, hit.source_id, seen)
            if concept is None:
                continue
            metadata = concept_to_index_document(concept).metadata

            if status_kind(concept.status) == "retired" and concept.superseded_by:
                replacement_id = _normalize_concept_reference(concept.superseded_by)
                replacement = store.get_concept(replacement_id) if replacement_id else None
                if replacement is not None and is_concept_fresh(
                    concept_to_index_document(replacement).metadata
                ):
                    report.replaced_concept_ids.append(concept.id or "")
                    if len(raw_concepts) < limit and replacement.id not in seen:
                        seen.add(replacement.id or replacement_id)
                        raw_concepts.append(replacement)
                else:
                    report.excluded_stale_count += 1
                continue

            if not is_concept_fresh(metadata):
                if is_concept_stale(metadata) or status_kind(concept.status) in {
                    "retired",
                    "unknown",
                }:
                    report.excluded_stale_count += 1
                else:
                    report.excluded_draft_count += 1
                continue

            if len(raw_concepts) < limit:
                raw_concepts.append(concept)

        report.concepts = [concept_view(concept) for concept in raw_concepts]
        return report

    async def upsert_concept(self, concept: OkfConcept) -> OkfConceptView:
        """Persist a concept and refresh its knowledge-index projection."""
        clean = coerce_concept(concept)
        await self.upsert_concepts([clean])
        return concept_view(clean)

    async def upsert_concepts(self, concepts: list[OkfConcept]) -> int:
        """Persist several concepts with a single index refresh."""
        if not concepts:
            return 0
        store = self._store()
        stored = await asyncio.to_thread(
            store.upsert_concepts, [coerce_concept(concept) for concept in concepts]
        )
        await self._refresh_index()
        return stored

    async def verify_concept(
        self,
        concept_id: str,
        *,
        actor: str,
        stale_after: str | None = None,
    ) -> OkfConceptView | None:
        """Record a human verification for an existing concept."""
        existing = await self._get_concept_model(concept_id)
        if existing is None:
            return None
        verified = stamp_human_verification(existing, actor=actor, stale_after=stale_after)
        return await self.upsert_concept(verified)

    async def update_concept(self, concept: OkfConcept, *, actor: str) -> OkfConceptView:
        """Apply server provenance to a human edit and persist it."""
        clean = strip_derived_fields(concept)
        existing = await self._get_concept_model(clean.id or "")
        return await self.upsert_concept(stamp_human_edit(existing, clean, actor=actor))

    async def save_agent_concept(
        self,
        *,
        concept: OkfConcept,
        agent: str,
        chat_session_id: str | None = None,
    ) -> OkfConceptView:
        """Persist an agent-authored concept as a draft for human review.

        A new agent concept starts as ``draft`` so it is not served as current
        knowledge until a person reviews it. Updating an existing concept keeps
        its lifecycle status and prior verification events (the content change
        makes them non-current for the trust tier) and refreshes ``generated``.
        """
        concept_id = concept.id or _concept_id_for(concept)
        existing = await self._get_concept_model(concept_id)

        existing_attestation = existing.attestation if existing is not None else None
        status = existing.status if existing is not None else DRAFT_STATUS
        verified = list(existing_attestation.verified) if existing_attestation else []
        incoming_attestation = concept.attestation
        base_attestation = incoming_attestation or existing_attestation or OkfAttestation()
        if existing_attestation is not None:
            preserved = {
                field: getattr(base_attestation, field) or getattr(existing_attestation, field)
                for field in _PRESERVED_ATTESTATION_FIELDS
            }
            base_attestation = base_attestation.model_copy(update=preserved)

        saved = concept.model_copy(
            update={
                "id": concept_id,
                "type": concept.type or "Note",
                "title": concept.title or concept.id or concept_id,
                "status": status,
                "metadata": {**dict(concept.metadata), "chat_session_id": chat_session_id},
                "attestation": base_attestation.model_copy(
                    update={"generated": _provenance(agent), "verified": verified}
                ),
            }
        )
        return await self.upsert_concept(saved)

    async def delete_concept(self, concept_id: str) -> bool:
        """Remove a concept (and its index projection). Returns whether it existed."""
        store = self._store()
        deleted = await asyncio.to_thread(store.delete_concept, concept_id)
        if not deleted:
            return False
        await self._refresh_index()
        return True

    async def _refresh_index(self) -> None:
        # Recreate the whole ``knowledge`` scope so deleted concepts cannot
        # linger as stale index documents. The corpus is small (hundreds of
        # concepts), so a full rebuild is cheap and always consistent.
        await self._index_service.index_knowledge(recreate=True)


def _concept_id_from_hit(source_id: object) -> str:
    return str(source_id or "").removeprefix(f"{_KNOWLEDGE_SCOPE}:")


def _load_hit_concept(
    store: OkfConceptStore,
    source_id: object,
    seen: set[str],
) -> OkfConcept | None:
    """Resolve a search hit to its durable concept, once per concept id."""
    concept_id = _concept_id_from_hit(source_id)
    if not concept_id or concept_id in seen:
        return None
    seen.add(concept_id)
    return store.get_concept(concept_id)


def _normalize_concept_reference(reference: str) -> str:
    """Normalize a link/superseded_by target into a bundle-relative concept id."""
    text = reference.strip()
    if not text or "://" in text:
        return ""
    text = text.split("#", 1)[0]
    text = urllib.parse.unquote(text)
    text = text.lstrip("/")
    if text.endswith(".md"):
        text = text[: -len(".md")]
    return text


def _normalize_actor(actor: str) -> str:
    """Normalize an actor label to the OKF v0.3 convention.

    OKF prescribes ``human:<id>`` for people, ``team:<id>`` for groups,
    ``process:<id>`` for automated processes, and ``<producer>/<version>`` for
    agent/tool producers. Kontext's auth layer emits ``User:<id>`` /
    ``ServiceAccount:<id>``; map those prefixes and leave already-conformant
    values (``human:``/``process:``/``*:*`` or a producer with a slash)
    untouched.
    """
    if ":" in actor:
        prefix, _, rest = actor.partition(":")
        if prefix.lower() == "user":
            return f"human:{rest}"
        if prefix.lower() == "serviceaccount":
            return f"process:{rest}"
    return actor


def _provenance(actor: str) -> OkfProvenanceActor:
    return OkfProvenanceActor(by=_normalize_actor(actor), at=datetime.now(UTC))


def _concept_id_for(draft: OkfConcept) -> str:
    slug = _SLUG_PATTERN.sub("-", (draft.title or "").lower()).strip("-")
    return f"concepts/{slug or 'untitled'}"


def _content_changed(existing: OkfConcept, edited: OkfConcept) -> bool:
    return any(getattr(existing, field) != getattr(edited, field) for field in _CONTENT_FIELDS)


def stamp_human_edit(
    existing: OkfConcept | OkfConceptView | None,
    edited: OkfConcept | OkfConceptView,
    *,
    actor: str,
    now: datetime | None = None,
) -> OkfConcept:
    """Apply server-side provenance rules to a human edit from the UI/API.

    * Content changes stamp ``generated = {by: human:<actor>, at: now}``; a
      pure metadata/lifecycle edit keeps the existing ``generated``.
    * The server owns the ``verified`` history: client-sent verification events
      are ignored, existing events are preserved. Verifying is an explicit
      action (:func:`stamp_human_verification`), not a side effect of editing.
    * A deprecated concept is no longer current, so an edit does not resurrect
      it; the caller chooses the status explicitly.
    """
    edited_clean = strip_derived_fields(edited)
    existing_clean = strip_derived_fields(existing) if existing is not None else None
    normalized_actor = _normalize_actor(actor)
    existing_attestation = existing_clean.attestation if existing_clean is not None else None
    edited_attestation = edited_clean.attestation or OkfAttestation()

    if existing_clean is None or _content_changed(existing_clean, edited_clean):
        generated = OkfProvenanceActor(by=normalized_actor, at=now or datetime.now(UTC))
    elif existing_attestation is not None:
        generated = existing_attestation.generated
    else:
        generated = None

    verified = list(existing_attestation.verified) if existing_attestation else []
    attestation = edited_attestation.model_copy(
        update={"generated": generated, "verified": verified}
    )
    return edited_clean.model_copy(update={"attestation": attestation})


def stamp_human_verification(
    concept: OkfConcept | OkfConceptView,
    *,
    actor: str,
    now: datetime | None = None,
    stale_after: str | None = None,
) -> OkfConcept:
    """Record a human verification event for a concept (OKF v0.3 §5.2, §5.3).

    Appends ``{by: human:<actor>, at: now}`` to ``verified``. ``stale_after``
    is refreshed to the supplied value, or cleared when the current review date
    has already passed so a verified concept becomes fresh again. Draft and
    unknown statuses are promoted to ``stable``.
    """
    from kontext.okf.trust import parse_instant

    concept = strip_derived_fields(concept)
    moment = now or datetime.now(UTC)
    normalized_actor = _normalize_actor(actor)
    attestation = concept.attestation or OkfAttestation()
    updates: dict[str, object] = {
        "verified": [
            *attestation.verified,
            OkfProvenanceActor(by=normalized_actor, at=moment),
        ]
    }

    if stale_after is not None and stale_after.strip():
        parsed_stale = parse_instant(stale_after)
        if parsed_stale is None:
            raise ValueError("staleAfter must be an ISO 8601 date or datetime")
        updates["stale_after"] = parsed_stale
    elif attestation.stale_after is not None:
        current_stale = parse_instant(attestation.stale_after)
        if current_stale is None or current_stale <= moment:
            updates["stale_after"] = None

    new_status = (
        ACTIVE_STATUS
        if status_kind(concept.status) in {"absent", "draft", "unknown"}
        else concept.status
    )

    return concept.model_copy(
        update={
            "status": new_status,
            "attestation": attestation.model_copy(update=updates),
        }
    )


def coerce_concept(concept: OkfConcept | OkfConceptView) -> OkfConcept:
    """Return the canonical stored concept model.

    Drops API-view fields and normalizes legacy lifecycle status values so
    nothing outside the OKF vocabulary is persisted.
    """
    clean = strip_derived_fields(concept)
    if clean.status is not None:
        normalized = normalize_status(clean.status)
        if normalized != clean.status:
            clean = clean.model_copy(update={"status": normalized})
    return clean


__all__ = [
    "ACTIVE_STATUS",
    "DRAFT_STATUS",
    "OKFKnowledgeService",
    "coerce_concept",
    "stamp_human_edit",
    "stamp_human_verification",
    "validate_concept_id",
]
