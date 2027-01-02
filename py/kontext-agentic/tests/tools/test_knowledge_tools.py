"""Tests for the Knowledge (OKF) agent tools."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from kontext.agentic.core.tools import get_declared_tool_meta
from kontext.agentic.tools.knowledge_tools import KnowledgeTools
from kontext.common.protocols import KnowledgeSearchReport
from kontext.okf import concept_view
from kontext.schema import (
    KnowledgeSaveResult,
    KnowledgeSearchResult,
    OkfConcept,
    OkfConceptView,
)


class _FakeKnowledgeService:
    def __init__(self, concepts: list[OkfConcept] | None = None) -> None:
        self._concepts = {c.id: c for c in (concepts or [])}
        self.report = KnowledgeSearchReport()
        self.saved: OkfConcept | None = None

    async def search_concepts(self, query: str, limit: int = 10):
        return list(self.report.concepts)[:limit]

    async def search_concepts_with_report(self, query: str, limit: int = 10):
        return self.report

    async def get_concept(self, concept_id: str):
        concept = self._concepts.get(concept_id)
        return concept_view(concept) if concept is not None else None

    async def get_current_concept(self, concept_id: str):
        concept = self._concepts.get(concept_id)
        if concept is None or (concept.status or "").lower() in {"draft", "deprecated"}:
            return None
        return concept_view(concept)

    async def save_agent_concept(self, *, concept, agent, chat_session_id=None):
        saved = concept.model_copy(update={"id": concept.id or "concepts/draft", "status": "draft"})
        self.saved = saved
        self._concepts[saved.id] = saved
        return concept_view(saved)

    async def list_concepts(self):
        return [concept_view(concept) for concept in self._concepts.values()]


def _toolkit(service: _FakeKnowledgeService) -> KnowledgeTools:
    provider = SimpleNamespace(get_knowledge_service=lambda: service)
    project = SimpleNamespace(id="00000000-0000-0000-0000-000000000001", project_name="Test")
    return KnowledgeTools(project=project, runtime_provider=provider)  # type: ignore[arg-type]


def _parse(result: str) -> dict:
    return json.loads(result)


def test_knowledge_tools_declare_typed_result_classes() -> None:
    search_meta = get_declared_tool_meta(KnowledgeTools.search_knowledge)
    save_meta = get_declared_tool_meta(KnowledgeTools.save_knowledge_concept)
    get_meta = get_declared_tool_meta(KnowledgeTools.get_knowledge_concept)
    assert search_meta is not None and search_meta.result_class is KnowledgeSearchResult
    assert save_meta is not None and save_meta.result_class is KnowledgeSaveResult
    assert get_meta is not None and get_meta.result_class is KnowledgeSearchResult


@pytest.mark.asyncio
async def test_search_reports_trust_tier_and_excluded_concepts() -> None:
    revenue = OkfConceptView.model_validate(
        {
            "id": "metrics/revenue",
            "type": "Metric",
            "title": "Revenue",
            "stale": False,
            "agentVisible": True,
            "trustTier": "human-reviewed",
        }
    )
    service = _FakeKnowledgeService()
    service.report = KnowledgeSearchReport(
        concepts=[revenue],
        excluded_draft_count=2,
        excluded_stale_count=1,
        replaced_concept_ids=["metrics/old-revenue"],
    )

    result = _parse(await _toolkit(service).search_knowledge("revenue"))

    assert result["success"] is True
    assert [c["id"] for c in result["concepts"]] == ["metrics/revenue"]
    message = result["message"]
    assert "Trust tiers: metrics/revenue (human-reviewed)." in message
    assert "awaiting human review" in message
    assert "stale or retired" in message
    assert "metrics/old-revenue" in message


@pytest.mark.asyncio
async def test_get_knowledge_concept_by_id() -> None:
    revenue = OkfConcept(id="metrics/revenue", type="Metric", title="Revenue")
    service = _FakeKnowledgeService([revenue])

    found = _parse(await _toolkit(service).get_knowledge_concept("metrics/revenue"))
    assert found["success"] is True
    assert found["concepts"][0]["id"] == "metrics/revenue"

    missing = _parse(await _toolkit(service).get_knowledge_concept("missing/one"))
    assert missing["success"] is False


@pytest.mark.asyncio
async def test_save_knowledge_concept_creates_draft_with_sources() -> None:
    service = _FakeKnowledgeService()
    result = _parse(
        await _toolkit(service).save_knowledge_concept(
            title="Gross Margin",
            body="margin = (revenue - cost) / revenue",
            concept_type="Metric",
            sources=["https://wiki.example/margin"],
            tags=["finance"],
        )
    )

    assert result["success"] is True
    saved = service.saved
    assert saved is not None
    assert saved.status == "draft"
    assert saved.attestation is not None
    assert saved.attestation.sources[0].resource == "https://wiki.example/margin"
    assert "draft" in result["message"].lower()
