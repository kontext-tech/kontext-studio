"""Knowledge curation and retrieval contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from kontext.schema import OkfConcept, OkfConceptView


@dataclass
class KnowledgeSearchReport:
    """Outcome of a curated-knowledge search, including curation signals.

    ``concepts`` are the current, fresh hits (with deprecated concepts replaced
    by their ``superseded_by`` target); each carries its server-computed trust
    tier. The excluded counts tell the caller that matches exist but are not
    yet usable, so the agent can ask a person to review them instead of
    guessing.
    """

    concepts: list[OkfConceptView] = field(default_factory=list)
    excluded_draft_count: int = 0
    excluded_stale_count: int = 0
    replaced_concept_ids: list[str] = field(default_factory=list)


class IKnowledgeServiceProtocol(Protocol):
    """Protocol for durable OKF knowledge curation and retrieval."""

    async def list_concepts(self) -> list[OkfConceptView]: ...

    async def get_concept(self, concept_id: str) -> OkfConceptView | None: ...

    async def get_current_concept(self, concept_id: str) -> OkfConceptView | None: ...

    async def search_concepts(self, query: str, limit: int = 10) -> list[OkfConceptView]: ...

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
    ) -> OkfConceptView: ...

    async def upsert_concept(self, concept: OkfConcept) -> OkfConceptView: ...

    async def upsert_concepts(self, concepts: list[OkfConcept]) -> int: ...

    async def verify_concept(
        self,
        concept_id: str,
        *,
        actor: str,
        stale_after: str | None = None,
    ) -> OkfConceptView | None: ...

    async def update_concept(self, concept: OkfConcept, *, actor: str) -> OkfConceptView: ...

    async def delete_concept(self, concept_id: str) -> bool: ...
