"""Tests for the durable OKF knowledge curation service."""

from __future__ import annotations

import uuid

import pytest

from kontext.catalog.indexing.catalog_index import parse_catalog_resource
from kontext.catalog.indexing.embedding import LocalHashEmbedding
from kontext.catalog.indexing.lancedb_index import LanceDBKnowledgeIndex
from kontext.catalog.knowledge_service import (
    ACTIVE_STATUS,
    DRAFT_STATUS,
    OKFKnowledgeService,
    stamp_human_edit,
    stamp_human_verification,
)
from kontext.okf import OkfConceptStore
from kontext.schema import OkfConcept


@pytest.fixture
def service(tmp_path, monkeypatch):
    store = OkfConceptStore(tmp_path / "okf")
    monkeypatch.setattr(
        "kontext.okf.store.OkfConceptStore.for_project",
        classmethod(lambda cls, project_id: store),
    )
    svc = OKFKnowledgeService(str(uuid.uuid4()))
    # Point the index at a temp vector dir so no real project storage is touched.
    svc._index_service._knowledge_index = LanceDBKnowledgeIndex(
        str(tmp_path / "vector"),
        embedding_provider=LocalHashEmbedding(),
    )
    return svc


@pytest.mark.asyncio
async def test_upsert_and_get_concept(service):
    concept = OkfConcept(id="metrics/revenue", type="Metric", title="Revenue")
    saved = await service.upsert_concept(concept)
    assert saved.id == "metrics/revenue"
    fetched = await service.get_concept("metrics/revenue")
    assert fetched is not None
    assert fetched.title == "Revenue"


@pytest.mark.asyncio
async def test_save_agent_concept_is_draft_until_human_verifies(service):
    draft = OkfConcept(id="", type="Metric", title="Weekly Active Users", body="WAU = ...")
    saved = await service.save_agent_concept(
        concept=draft, agent="kontext-agent/1.0", chat_session_id="chat-1"
    )
    assert saved.status == DRAFT_STATUS
    assert saved.id == "concepts/weekly-active-users"
    assert saved.attestation is not None
    assert saved.attestation.generated is not None
    assert saved.attestation.generated.by == "kontext-agent/1.0"
    assert saved.metadata["chat_session_id"] == "chat-1"

    # Drafts are not served as current knowledge, but the search reports them.
    assert not any(c.id == saved.id for c in await service.search_concepts("Weekly Active Users"))
    report = await service.search_concepts_with_report("Weekly Active Users")
    assert report.concepts == []
    assert report.excluded_draft_count >= 1

    verified = stamp_human_verification(saved, actor="User:alice-uuid")
    assert verified.status == ACTIVE_STATUS
    await service.upsert_concept(verified)

    found = await service.search_concepts("Weekly Active Users")
    assert any(c.id == saved.id for c in found)


@pytest.mark.asyncio
async def test_agent_update_keeps_id_and_verification_history(service):
    first = await service.save_agent_concept(
        concept=OkfConcept(id="", type="Metric", title="Gross Margin", body="v1"),
        agent="kontext-agent/1.0",
    )
    verified = stamp_human_verification(first, actor="User:alice-uuid")
    await service.upsert_concept(verified)

    updated = await service.save_agent_concept(
        concept=OkfConcept(
            id="concepts/gross-margin", type="Metric", title="Gross Margin", body="v2"
        ),
        agent="kontext-agent/1.0",
    )
    assert updated.id == "concepts/gross-margin"
    assert updated.status == ACTIVE_STATUS
    assert updated.attestation is not None
    assert len(updated.attestation.verified) == 1


@pytest.mark.asyncio
async def test_search_follows_superseded_by_and_reports_trust_tier(service):
    from kontext.catalog.knowledge_service import stamp_human_verification

    revenue = OkfConcept(
        id="metrics/revenue",
        type="Metric",
        title="Revenue",
        status="stable",
    )
    await service.upsert_concepts(
        [
            stamp_human_verification(revenue, actor="User:alice-uuid"),
            OkfConcept(
                id="metrics/old-revenue",
                type="Metric",
                title="Old revenue metric",
                status="deprecated",
                superseded_by="/metrics/revenue.md",
            ),
        ]
    )

    report = await service.search_concepts_with_report("Old revenue metric", limit=1)
    assert [c.id for c in report.concepts] == ["metrics/revenue"]
    assert "metrics/old-revenue" in report.replaced_concept_ids
    assert report.concepts[0].trust_tier == "human-reviewed"
    assert report.concepts[0].agent_visible is True


def test_stamp_human_edit_tracks_content_changes():
    from datetime import UTC, datetime

    from kontext.okf import OkfAttestation, OkfProvenanceActor

    existing = OkfConcept(
        id="metrics/revenue",
        type="Metric",
        title="Revenue",
        body="Old",
        attestation=OkfAttestation(
            generated=OkfProvenanceActor(by="human:alice", at=datetime(2026, 1, 1, tzinfo=UTC)),
            verified=[OkfProvenanceActor(by="human:alice", at=datetime(2026, 1, 2, tzinfo=UTC))],
        ),
    )

    # A tag-only edit is not a content change: generated stays, verified stays.
    tag_edit = existing.model_copy(update={"tags": ["finance"]})
    stamped_tag = stamp_human_edit(existing, tag_edit, actor="User:bob-uuid")
    assert stamped_tag.attestation is not None
    assert stamped_tag.attestation.generated is not None
    assert stamped_tag.attestation.generated.by == "human:alice"

    # A body edit refreshes generated and keeps the verification history.
    body_edit = existing.model_copy(update={"body": "New"})
    stamped_body = stamp_human_edit(existing, body_edit, actor="User:bob-uuid")
    assert stamped_body.attestation is not None
    assert stamped_body.attestation.generated is not None
    assert stamped_body.attestation.generated.by == "human:bob-uuid"
    assert [v.by for v in stamped_body.attestation.verified] == ["human:alice"]


def test_stamp_human_verification_rejects_bad_stale_after():
    concept = OkfConcept(id="metrics/revenue", type="Metric", title="Revenue")
    with pytest.raises(ValueError, match="staleAfter"):
        stamp_human_verification(concept, actor="User:a", stale_after="not-a-date")


@pytest.mark.asyncio
async def test_delete_concept_removes_from_store(service):
    concept = OkfConcept(id="notes/tmp", type="Note", title="Temporary")
    await service.upsert_concept(concept)
    assert await service.delete_concept("notes/tmp") is True
    assert await service.get_concept("notes/tmp") is None
    assert await service.delete_concept("notes/tmp") is False


class _FakeCatalogData:
    """Minimal catalog data double for hydration tests (no database needed)."""

    def __init__(self) -> None:
        from types import SimpleNamespace

        self.connection = SimpleNamespace(id="conn-1", display_name="Chinook")
        self.entity = SimpleNamespace(
            id="entity-1",
            connection_id="conn-1",
            namespace_name="main",
            entity_name="Invoice",
            description="One row per customer invoice.",
            entity_type="table",
        )

    def list_connections(self):
        return [self.connection]

    def list_entities(self, *, connection_id=None, namespace_name=None):
        return [self.entity]

    def get_entity_detail(self, entity_id):
        from types import SimpleNamespace

        return SimpleNamespace(
            entity=self.entity,
            columns=[
                SimpleNamespace(name="InvoiceId", data_type="INTEGER"),
                SimpleNamespace(name="Total", data_type="NUMERIC"),
            ],
        )


@pytest.mark.asyncio
async def test_entity_concept_hydrates_catalog_schema_into_index_only(service):
    service._index_service._catalog_data_service = _FakeCatalogData()
    concept = OkfConcept(
        id="entities/invoice",
        type="Entity",
        title="Invoice",
        body="One row per invoice.",
        status="stable",
        resource="kontext://catalog/Chinook/main/Invoice",
    )
    await service.upsert_concepts([concept])

    hits = service._index_service._knowledge_index.search(
        "Invoice", limit=5, filters={"scope": "knowledge"}
    )
    hydrated = next(hit for hit in hits if hit.document_id == "knowledge:entities/invoice")
    assert "Live columns: InvoiceId (INTEGER), Total (NUMERIC)" in hydrated.content
    assert "Catalog description: One row per customer invoice." in hydrated.content
    assert hydrated.metadata["catalog_entity_id"] == "entity-1"
    assert hydrated.metadata["catalog_column_names"] == ["InvoiceId", "Total"]

    # The durable OKF concept stays free of copied catalog facts.
    stored = await service.get_concept("entities/invoice")
    assert stored is not None
    assert "Live columns" not in (stored.body or "")
    assert stored.resource == "kontext://catalog/Chinook/main/Invoice"


@pytest.mark.asyncio
async def test_concept_with_unknown_catalog_resource_is_indexed_without_hydration(service):
    class _EmptyCatalogData:
        def list_connections(self):
            return []

    service._index_service._catalog_data_service = _EmptyCatalogData()
    concept = OkfConcept(
        id="entities/missing",
        type="Entity",
        title="Missing",
        status="stable",
        resource="kontext://catalog/Nope/main/Missing",
    )
    await service.upsert_concepts([concept])
    hits = service._index_service._knowledge_index.search(
        "Missing", limit=5, filters={"scope": "knowledge"}
    )
    hit = next(h for h in hits if h.document_id == "knowledge:entities/missing")
    assert "Live columns" not in hit.content


def test_parse_catalog_resource():
    assert parse_catalog_resource("kontext://catalog/Chinook/main/Invoice") == (
        "Chinook",
        "main",
        "Invoice",
    )
    assert parse_catalog_resource("kontext://catalog/My%20Conn/main/orders") == (
        "My Conn",
        "main",
        "orders",
    )
    assert parse_catalog_resource("https://wiki.example/metric") is None
    assert parse_catalog_resource("kontext://catalog/only/two") is None
    assert parse_catalog_resource(None) is None
