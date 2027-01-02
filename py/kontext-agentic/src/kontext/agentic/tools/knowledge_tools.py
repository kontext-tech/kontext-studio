"""Knowledge (OKF) tools for curated business context.

Agents use these tools to look up curated concepts (metric definitions, join
semantics, golden queries) and to save new concepts directly into the project's
knowledge store. Agent-saved concepts start as drafts and become usable once a
person reviews and verifies them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from kontext.agentic.core import RuntimeToolContextProtocol
from kontext.agentic.core.tools import tool_meta
from kontext.schema import (
    KnowledgeSaveResult,
    KnowledgeSearchResult,
    OkfAttestation,
    OkfConcept,
    OkfSource,
)

from .kontext_toolkit import KontextToolkit, ToolkitScope

if TYPE_CHECKING:
    from kontext.common.protocols import AIToolkitServiceProviderProtocol
    from kontext.schema import ProjectModel


class KnowledgeTools(KontextToolkit):
    """Toolkit for searching and saving curated OKF knowledge."""

    def __init__(
        self,
        project: ProjectModel | None = None,
        runtime_provider: AIToolkitServiceProviderProtocol | None = None,
        session_id: str | None = None,
        chat_session_id: str | None = None,
        scope: ToolkitScope | None = None,
    ) -> None:
        super().__init__(
            name="KnowledgeTools",
            project=project,
            runtime_provider=runtime_provider,
            session_id=session_id,
            chat_session_id=chat_session_id,
            scope=scope,
            tools=[
                self.search_knowledge,
                self.get_knowledge_concept,
                self.save_knowledge_concept,
            ],
        )

    def _knowledge_service(self):
        if not self.runtime_provider:
            return None
        return self.runtime_provider.get_knowledge_service()

    @tool_meta(KnowledgeSearchResult, display_name="Search Curated Knowledge")
    async def search_knowledge(
        self,
        query: str,
        limit: int = 5,
        run_context: RuntimeToolContextProtocol | None = None,
    ) -> str:
        """Search curated business knowledge (metric definitions, join rules, business rules).

        Use catalog tools for schema facts (tables, columns, types); use this tool for
        meaning, rules, and trust. Prefer human-reviewed concepts and cite the concept id.
        Use this before writing SQL when the request references business terms, KPIs, or
        documented relationships that may be defined outside the schema.

        :param query: Natural language search query describing what you need.
        :param limit: Maximum number of concepts to return (default 5).
        """
        try:
            service = self._knowledge_service()
            if service is None:
                raise RuntimeError("Curated knowledge search is unavailable in this runtime.")
            report = await service.search_concepts_with_report(query, limit=limit)
            message = (
                f"Found {len(report.concepts)} curated concepts."
                if report.concepts
                else "No relevant curated knowledge found."
            )
            tiers = ", ".join(
                f"{concept.id} ({concept.trust_tier})" for concept in report.concepts if concept.id
            )
            if tiers:
                message += f" Trust tiers: {tiers}."
            if report.excluded_draft_count:
                message += (
                    f" {report.excluded_draft_count} matching draft concept(s) are awaiting "
                    "human review and are not served yet; ask the user to review them."
                )
            if report.excluded_stale_count:
                message += (
                    f" {report.excluded_stale_count} matching concept(s) are stale or retired "
                    "and were excluded; tell the user they need review."
                )
            if report.replaced_concept_ids:
                message += (
                    " Deprecated concept(s) "
                    + ", ".join(report.replaced_concept_ids)
                    + " were replaced by their superseding concept."
                )
            return self._create_result(
                success=True,
                result_class=KnowledgeSearchResult,
                message=message,
                concepts=report.concepts,
            )
        except Exception as exc:
            return self._create_result(
                success=False,
                result_class=KnowledgeSearchResult,
                message="Knowledge search failed",
                error=str(exc),
            )

    @tool_meta(KnowledgeSearchResult, display_name="Get Curated Concept")
    async def get_knowledge_concept(
        self,
        concept_id: str,
        run_context: RuntimeToolContextProtocol | None = None,
    ) -> str:
        """Read one curated concept by its exact id.

        Use this when a search result or the user names a specific concept id
        (for example ``metrics/revenue``) and you need its full definition.

        :param concept_id: Stable concept id (bundle path without ``.md``).
        """
        try:
            service = self._knowledge_service()
            if service is None:
                raise RuntimeError("Curated knowledge is unavailable in this runtime.")
            concept = await service.get_current_concept(concept_id)
            if concept is None:
                return self._create_result(
                    success=False,
                    result_class=KnowledgeSearchResult,
                    message="Knowledge concept not found",
                    error=f"No curated concept with id '{concept_id}'.",
                )
            return self._create_result(
                success=True,
                result_class=KnowledgeSearchResult,
                message=f"Found curated concept '{concept_id}'.",
                concepts=[concept],
            )
        except Exception as exc:
            return self._create_result(
                success=False,
                result_class=KnowledgeSearchResult,
                message="Knowledge lookup failed",
                error=str(exc),
            )

    @tool_meta(KnowledgeSaveResult, display_name="Save Curated Concept")
    async def save_knowledge_concept(
        self,
        title: str,
        body: str,
        concept_type: str = "Metric",
        description: str | None = None,
        tags: list[str] | None = None,
        concept_id: str | None = None,
        resource: str | None = None,
        sources: list[str] | None = None,
        run_context: RuntimeToolContextProtocol | None = None,
    ) -> str:
        """Save a curated knowledge concept as a draft for human review.

        Use this when you and the user have agreed on a durable business
        definition (e.g. a metric formula or an approved join path). New
        concepts start as ``draft`` and are NOT served as current knowledge
        until a person reviews and verifies them; tell the user where to review
        it (Knowledge → Drafts).

        :param title: Short human-readable concept title.
        :param body: Markdown body with the definition, formula, or notes.
            Reference related tables or concepts as ordinary markdown links
            (OKF §6), e.g. ``[orders](/tables/orders.md)``.
        :param concept_type: Concept type, e.g. Metric, Entity, Join, Query.
        :param description: Optional one-line summary.
        :param tags: Optional tags for organization.
        :param concept_id: Existing concept id to update instead of creating a
            new concept (derived from the title when omitted).
        :param resource: Optional canonical URI of the asset the concept is about.
        :param sources: Optional list of source resource URLs backing the concept.
        """
        try:
            service = self._knowledge_service()
            if service is None:
                raise RuntimeError("Curated knowledge is unavailable in this runtime.")
            source_entries = [
                OkfSource(resource=url.strip()) for url in (sources or []) if url and url.strip()
            ]
            draft = OkfConcept(
                id=concept_id or None,
                type=concept_type,
                title=title,
                description=description,
                resource=resource,
                body=body,
                tags=tags or [],
                attestation=OkfAttestation(sources=source_entries) if source_entries else None,
            )
            saved = await service.save_agent_concept(
                concept=draft,
                # OKF actor convention: ``<producer>/<version>`` for agents.
                agent="kontext-agent/1.0",
                chat_session_id=self.chat_session_id,
            )
            return self._create_result(
                success=True,
                result_class=KnowledgeSaveResult,
                message=(
                    f"Saved draft concept '{saved.title}' (id: {saved.id}). "
                    "A person must review and verify it in Knowledge before agents use it."
                ),
                concept=saved,
            )
        except Exception as exc:
            return self._create_result(
                success=False,
                result_class=KnowledgeSaveResult,
                message="Knowledge save failed",
                error=str(exc),
            )
