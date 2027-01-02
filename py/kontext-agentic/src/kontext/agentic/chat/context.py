"""Chat agent context assembly and token-usage accounting.

Each concern is independently testable while the chat workflow stays a thin
orchestration layer:

- `build_agent_creation_context` — assembles the creation context
  (model runtime, attached data) used by agent creation.
- `resolve_run_state_store` — resolves the provider-owned run-state store,
  used by agent creation, history reads, and title fallback.
- `record_session_token_usage` — post-run token delta/cumulative persistence.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

from kontext.agentic.core import AgentCreationContext
from kontext.common.catalog.catalog_aliases import (
    DataSourceScope,
    resolve_data_source_scopes,
)
from kontext.common.constants import AgentTaskProfile
from kontext.common.contracts import ResolvedModelConfig
from kontext.common.utils.datetime_utils import utc_now
from kontext.jobs.working_table_hydration import working_table_name
from kontext.llm import (
    resolve_context_window,
    resolve_default_model_selection,
    resolve_model_selection,
)
from kontext.schema import ArtifactType

from ..utils import AgentConfigBuilder
from .attachments import (
    build_attached_data_sources,
    build_attached_data_summary,
)
from .errors import ChatServiceError
from .model_runtime_resolver import build_model_runtime
from .sessions import load_chat_session

if TYPE_CHECKING:
    from kontext.common.protocols import (
        ChatSessionServiceProtocol,
        RuntimeProviderProtocol,
        SessionPersistenceProtocol,
    )
    from kontext.schema import ChatRequest, ChatSessionModel, ProjectModel


logger = logging.getLogger(__name__)


def resolve_run_state_store(
    runtime_provider: RuntimeProviderProtocol,
) -> SessionPersistenceProtocol:
    """Resolve the provider-owned run-state store for the project."""
    store = runtime_provider.get_agent_run_state_service()
    if store is None:
        raise RuntimeError("Agent run-state persistence is not available in this runtime.")
    return store


async def _load_session(
    chat_request: ChatRequest,
    runtime_provider: RuntimeProviderProtocol,
    log: logging.Logger,
) -> ChatSessionModel | None:
    """Resolve the chat session from the request via the runtime provider."""
    if not chat_request.session_id:
        return None
    try:
        return await load_chat_session(
            chat_session_id=chat_request.session_id,
            chat_session_service=runtime_provider.get_chat_session_service(),
        )
    except Exception as exc:
        log.warning("Failed to fetch session info: %s", exc)
        return None


def _resolve_model_binding(
    session: ChatSessionModel | None,
    log: logging.Logger,
) -> ResolvedModelConfig:
    """Resolve the session's live model binding or the application default."""
    if session is None or not session.model_selection_id:
        return resolve_default_model_selection()
    log.info(
        "Using model selection %s from session %s",
        session.model_selection_id,
        session.id,
    )
    try:
        return resolve_model_selection(str(session.model_selection_id))
    except (LookupError, ValueError) as exc:
        raise ChatServiceError(400, str(exc)) from exc


async def _load_attached_data(
    session: ChatSessionModel | None,
    chat_session_service: ChatSessionServiceProtocol | None,
    log: logging.Logger,
) -> tuple[list | None, str | None]:
    """Build the session's attached data sources and their summary."""
    if session is None:
        return None, None
    if chat_session_service is None:
        raise RuntimeError("Chat session service is not available in this runtime.")
    try:
        attachment_context = await chat_session_service.get_attachment_context(str(session.id))
        attached_data_sources = build_attached_data_sources(attachment_context)
        return (
            attached_data_sources,
            build_attached_data_summary(attached_data_sources),
        )
    except Exception as exc:
        log.warning(
            "Failed to load attachment context for session %s: %s",
            session.id,
            exc,
        )
        return None, None


async def _load_data_sources(
    runtime_provider: RuntimeProviderProtocol,
    log: logging.Logger,
) -> list[DataSourceScope]:
    """Resolve the project's available data sources for agent context."""
    try:
        catalog_service = runtime_provider.get_catalog_service()
    except NotImplementedError:
        catalog_service = None
    if catalog_service is None:
        return []
    try:
        connections = await catalog_service.list_connections()
    except Exception as exc:
        log.warning("Failed to load data source scopes: %s", exc)
        return []
    return resolve_data_source_scopes(connections)


async def _load_working_tables_summary(
    session: ChatSessionModel | None,
    chat_session_service: ChatSessionServiceProtocol | None,
    session_persistence: SessionPersistenceProtocol | None,
    log: logging.Logger,
) -> str | None:
    """Build a compact summary of the chat's reusable working tables.

    Combines linked ``DATATABLE`` artifacts with the unpublished working tables
    recorded in the chat's persisted agent session state.
    """
    if session is None:
        return None
    session_id = str(session.id)
    working_tables: dict[str, str] = {}

    if chat_session_service is not None:
        try:
            artifacts = await chat_session_service.list_artifacts(session_id)
        except Exception as exc:
            log.warning("Failed to load working tables for session %s: %s", session_id, exc)
            artifacts = []
        for artifact in artifacts:
            if artifact.artifact_type == ArtifactType.DATATABLE and artifact.artifact_id:
                working_tables[str(artifact.artifact_id)] = artifact.title or "Data Table"

    if session_persistence is not None:
        try:
            raw_state = await session_persistence.load_runtime_state(session_id)
        except Exception as exc:
            log.debug("Failed to load persisted runtime state for session %s: %s", session_id, exc)
            raw_state = None
        if raw_state:
            try:
                descriptors = (
                    json.loads(raw_state)
                    .get("session_state", {})
                    .get("kontext", {})
                    .get("artifacts_by_id", {})
                )
            except (TypeError, ValueError, AttributeError):
                descriptors = {}
            for artifact_id, descriptor in (descriptors or {}).items():
                if not isinstance(descriptor, dict):
                    continue
                artifact_type = str(descriptor.get("artifact_type") or "")
                if artifact_type.lower() != ArtifactType.DATATABLE.value.lower():
                    continue
                working_tables.setdefault(
                    str(artifact_id), str(descriptor.get("title") or "Data Table")
                )

    lines = [
        f"- `workspace.main.{working_table_name(artifact_id)}` — {title} "
        f"(data_table_id: {artifact_id})"
        for artifact_id, title in working_tables.items()
    ]
    return "\n".join(lines) or None


async def build_agent_creation_context(
    chat_request: ChatRequest,
    runtime_provider: RuntimeProviderProtocol,
    project: ProjectModel,
    user_id: str | None = None,
    session: ChatSessionModel | None = None,
    *,
    logger_: logging.Logger | None = None,
) -> AgentCreationContext:
    """Assemble the neutral context shared by agent creation and history reads."""
    log = logger_ or logger

    if session is None:
        session = await _load_session(chat_request, runtime_provider, log)
    binding = _resolve_model_binding(session, log)
    model = build_model_runtime(binding)

    # The resolved binding is authoritative for model identity; it is passed
    # through as-is and is never projected into the behaviour config.
    config = AgentConfigBuilder.from_runtime_provider(
        runtime_provider=runtime_provider,
        task_profile=AgentTaskProfile.CHAT_PLANNING,
        reasoning_effort=model.binding.reasoning_effort,
    )

    query_session_id = chat_request.query_session_id
    if not query_session_id and session:
        query_session_id = session.query_session_id

    chat_session_service = runtime_provider.get_chat_session_service()
    attached_data_sources, attached_data_summary = await _load_attached_data(
        session,
        chat_session_service,
        log,
    )
    data_sources = await _load_data_sources(runtime_provider, log)
    session_persistence = resolve_run_state_store(runtime_provider)
    working_tables_summary = await _load_working_tables_summary(
        session, chat_session_service, session_persistence, log
    )

    return AgentCreationContext(
        config=config,
        project=project,
        runtime_provider=runtime_provider,
        model=model,
        session_id=(str(chat_request.session_id) if chat_request.session_id else None),
        user_id=user_id,
        query_session_id=query_session_id,
        data_sources=data_sources,
        attached_data_sources=attached_data_sources,
        attached_data_summary=attached_data_summary,
        working_tables_summary=working_tables_summary,
        session_persistence=session_persistence,
        context_window=resolve_context_window(model.binding),
    )


async def record_session_token_usage(
    *,
    token_delta: tuple[int, int],
    session_id: str,
    run_id: str | None,
    chat_session_service: ChatSessionServiceProtocol | None,
    previous_totals: tuple[int, int, int] | None = None,
    model_selection_id: str | None = None,
    last_turn_tokens_inbound: int | None = None,
    last_turn_tokens_outbound: int | None = None,
    last_turn_cache_read_tokens: int | None = None,
    cache_read_delta: int = 0,
    context_tokens: int | None = None,
    logger_: logging.Logger | None = None,
) -> None:
    """Persist one turn's usage onto the session's authoritative totals.

    ``previous_totals`` is the baseline loaded once at stream start, so the
    cumulative values, the streamed usage snapshots, and the time-series delta
    are all derived from the same starting point. If the stream-start baseline
    is unavailable, it is re-resolved through the provider service here and
    persistence is skipped when that fails, rather than overwriting stored
    totals from a zero baseline.
    """
    log = logger_ or logger
    try:
        if chat_session_service is None:
            log.warning("Skipping token usage persistence: chat session service unavailable")
            return
        if previous_totals is None:
            try:
                previous_session = await load_chat_session(
                    chat_session_id=session_id,
                    chat_session_service=chat_session_service,
                )
            except Exception as exc:
                log.warning(
                    "Skipping token usage persistence; previous session totals unavailable: %s",
                    exc,
                )
                return
            previous_totals = (
                (getattr(previous_session, "tokens_inbound", 0) or 0) if previous_session else 0,
                (getattr(previous_session, "tokens_outbound", 0) or 0) if previous_session else 0,
                (getattr(previous_session, "cache_read_tokens", 0) or 0) if previous_session else 0,
            )
            if model_selection_id is None and previous_session is not None:
                model_selection_id = getattr(previous_session, "model_selection_id", None)

        delta_inbound, delta_outbound = token_delta
        previous_inbound, previous_outbound, previous_cache_read = previous_totals

        tokens_inbound = previous_inbound + delta_inbound
        tokens_outbound = previous_outbound + delta_outbound
        cache_read_tokens = previous_cache_read + cache_read_delta

        # Record time-series entry with delta through the chat-session capability.
        try:
            await chat_session_service.record_token_usage_delta(
                session_id=session_id,
                previous_inbound=previous_inbound,
                previous_outbound=previous_outbound,
                current_inbound=tokens_inbound,
                current_outbound=tokens_outbound,
                model_selection_id=model_selection_id,
                job_run_id=run_id,
                consumed_at=utc_now(),
            )
        except Exception as exc:
            log.warning("Failed to record token usage time-series entry: %s", exc)

        # Update cumulative totals on the chat session.
        await chat_session_service.update_token_usage(
            session_id=session_id,
            tokens_inbound=tokens_inbound,
            tokens_outbound=tokens_outbound,
            cache_read_tokens=cache_read_tokens,
            context_tokens=context_tokens,
            last_turn_tokens_inbound=last_turn_tokens_inbound,
            last_turn_tokens_outbound=last_turn_tokens_outbound,
            last_turn_cache_read_tokens=last_turn_cache_read_tokens,
        )
    except Exception as exc:
        log.error("Failed to update token usage: %s", exc)
