"""Knowledge curation and retrieval contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from kontext.schema import OkfConcept


@dataclass
class KnowledgeSearchReport:
    """Outcome of a curated-knowledge search, including curation signals.

    ``concepts`` are the current, fresh hits (with deprecated concepts replaced
    by their ``superseded_by`` target). ``trust_tiers`` maps each returned
    concept id to its OKF v0.3 trust tier (OKF §5.3). The excluded counts tell
    the caller that matches exist but are not yet usable, so the agent can ask
    a person to review them instead of guessing.
    """

    concepts: list[OkfConcept] = field(default_factory=list)
    trust_tiers: dict[str, str] = field(default_factory=dict)
    excluded_draft_count: int = 0
    excluded_stale_count: int = 0
    replaced_concept_ids: list[str] = field(default_factory=list)


class IKnowledgeServiceProtocol(Protocol):
    """Protocol for durable OKF knowledge curation and retrieval."""

    async def list_concepts(self) -> list[OkfConcept]: ...

    async def list_concepts_with_warnings(self) -> tuple[list[OkfConcept], list[str]]: ...

    async def get_concept(self, concept_id: str) -> OkfConcept | None: ...

    async def get_current_concept(self, concept_id: str) -> OkfConcept | None: ...

    async def search_concepts(self, query: str, limit: int = 10) -> list[OkfConcept]: ...

    async def search_concepts_with_report(
        self,
        query: str,
        limit: int = 10,
    ) -> KnowledgeSearchReport: ...

    async def save_agent_concept(
        self,
        *,
        concept: OkfConcept,
        agent: str,
        chat_session_id: str | None = None,
    ) -> OkfConcept: ...

    async def upsert_concept(self, concept: OkfConcept) -> OkfConcept: ...

    async def upsert_concepts(self, concepts: list[OkfConcept]) -> int: ...

    async def delete_concept(self, concept_id: str) -> bool: ...
