"""Knowledge curation and retrieval contracts."""

from __future__ import annotations

from typing import Protocol

from kontext.schema import OkfConcept


class IKnowledgeServiceProtocol(Protocol):
    """Protocol for durable OKF knowledge curation and retrieval."""

    async def list_concepts(self) -> list[OkfConcept]: ...

    async def get_concept(self, concept_id: str) -> OkfConcept | None: ...

    async def search_concepts(self, query: str, limit: int = 10) -> list[OkfConcept]: ...

    async def save_agent_concept(
        self,
        *,
        concept: OkfConcept,
        agent: str,
        chat_session_id: str | None = None,
    ) -> OkfConcept: ...

    async def upsert_concept(self, concept: OkfConcept) -> OkfConcept: ...

    async def delete_concept(self, concept_id: str) -> bool: ...
