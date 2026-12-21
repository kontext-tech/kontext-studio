"""Tests for the durable OKF knowledge curation service."""

from __future__ import annotations

import uuid

import pytest

from kontext.catalog.indexing.embedding import LocalHashEmbedding
from kontext.catalog.indexing.lancedb_index import LanceDBKnowledgeIndex
from kontext.catalog.knowledge_service import (
    ACTIVE_STATUS,
    OKFKnowledgeService,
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
async def test_save_agent_concept_is_active_and_searchable(service):
    draft = OkfConcept(id="", type="Metric", title="Weekly Active Users", body="WAU = ...")
    saved = await service.save_agent_concept(
        concept=draft, agent="kontext-agent/1.0", chat_session_id="chat-1"
    )
    assert saved.status == ACTIVE_STATUS
    assert saved.attestation is not None
    assert saved.attestation.generated is not None
    assert saved.attestation.generated.by == "kontext-agent/1.0"
    assert saved.metadata["chat_session_id"] == "chat-1"

    found = await service.search_concepts("Weekly Active Users")
    assert any(c.id == saved.id for c in found)


@pytest.mark.asyncio
async def test_delete_concept_removes_from_store(service):
    concept = OkfConcept(id="notes/tmp", type="Note", title="Temporary")
    await service.upsert_concept(concept)
    assert await service.delete_concept("notes/tmp") is True
    assert await service.get_concept("notes/tmp") is None
    assert await service.delete_concept("notes/tmp") is False
