"""Chat agent context assembly and token-usage accounting.

Each concern is independently testable while the chat workflow stays a thin
orchestration layer:

- `build_agent_creation_context` — assembles the creation context
  (model runtime, attached data) used by agent creation.
- `build_run_state_store` — the one composition-owned run-state store factory,
  used by agent creation and history reads.
- `record_session_token_usage` — post-run token delta/cumulative persistence.
"""

from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING

from kontext.agentic.core import AgentCreationContext
from kontext.common.constants import AgentTaskProfile
from kontext.common.contracts import ResolvedModelConfig
from kontext.common.utils.datetime_utils import utc_now
from kontext.common.utils.json_compat import model_validate_stored
from kontext.data import AgentRunStateDataService, ChatSessionDataService
from kontext.llm import resolve_context_window, resolve_model_selection

from ..utils import AgentConfigBuilder
from .attachments import (
    build_attached_data_sources,
    build_attached_data_summary,
)
from .model_runtime import build_model_runtime
from .sessions import get_chat_session_resource

if TYPE_CHECKING:
    from kontext.common.protocols import IChatSessionProtocol, RuntimeProviderProtocol
    from kontext.data import ChatSessionTokenUsageDataService
    from kontext.schema import ChatRequest, ChatSessionModel, ProjectModel


logger = logging.getLogger(__name__)


def build_run_state_store(project_id: str | uuid.UUID) -> AgentRunStateDataService:
    """Build the platform-owned run-state store for a project.

    Composition owns the storage implementation; both agent creation and
    history reads go through this one factory.
    """
    return AgentRunStateDataService(str(project_id))


async def _load_session(
    chat_request: ChatRequest,
    runtime_provider: RuntimeProviderProtocol,
    log: logging.Logger,
) -> ChatSessionModel | None:
    """Resolve the chat session from the request (service first, resource fallback)."""
    if not chat_request.session_id:
        return None
    try:
        chat_session_service = runtime_provider.get_chat_session_service()
        if chat_session_service:
            return await chat_session_service.get_session(str(chat_request.session_id))
        return await get_chat_session_resource(
            project_id=uuid.UUID(str(chat_request.project_id)),
            chat_session_id=uuid.UUID(str(chat_request.session_id)),
        )
    except Exception as exc:
        log.warning("Failed to fetch session info: %s", exc)
        return None


async def _load_session_model_config(
    project_id: str, session: ChatSessionModel | None, log: logging.Logger
) -> ResolvedModelConfig | None:
    """Load the session's resolved model config."""
    if session is None:
        return None
    if session.model_selection_id:
        log.info(
            "Using model selection %s from session %s",
            session.model_selection_id,
            session.id,
        )
    try:
        raw_resolved_model_config = await ChatSessionDataService(
            project_id
        ).get_session_resolved_model_config_async(session.id)
        if raw_resolved_model_config:
            return model_validate_stored(ResolvedModelConfig, raw_resolved_model_config)
    except Exception as exc:
        log.warning(
            "Failed to load resolved model config for session %s: %s",
            session.id,
            exc,
        )
    return None


async def _resolve_effective_context_window(
    *,
    binding: ResolvedModelConfig,
    session: ChatSessionModel | None,
    project_id: str | uuid.UUID,
    log: logging.Logger,
) -> int | None:
    """Resolve the window from the live connection override, then the catalog."""
    context_window = resolve_context_window(binding)
    if session is not None and session.model_selection_id:
        try:
            live_binding = await resolve_model_selection(
                selection_id=str(session.model_selection_id),
                project_id=str(project_id),
            )
            context_window = resolve_context_window(live_binding)
        except Exception as exc:
            log.debug(
                "Using stored context window for session %s: %s",
                session.id,
                exc,
            )
    return context_window


async def _load_attached_data(
    project_id: str, session: ChatSessionModel | None, log: logging.Logger
) -> tuple[list | None, str | None]:
    """Build the session's attached data sources and their summary."""
    if session is None:
        return None, None
    try:
        attachment_context = await ChatSessionDataService(project_id).get_attachment_context_async(
            session.id
        )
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
    binding = await _load_session_model_config(project.id, session, log)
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

    attached_data_sources, attached_data_summary = await _load_attached_data(
        project.id, session, log
    )

    return AgentCreationContext(
        config=config,
        project=project,
        runtime_provider=runtime_provider,
        model=model,
        session_id=(str(chat_request.session_id) if chat_request.session_id else None),
        user_id=user_id,
        query_session_id=query_session_id,
        catalog_connection_id=(
            str(session.default_catalog_connection_id)
            if session and session.default_catalog_connection_id
            else None
        ),
        default_namespace=session.default_namespace if session else None,
        default_entity_id=(
            str(session.default_entity_id) if session and session.default_entity_id else None
        ),
        engine_type=session.engine_type if session else None,
        attached_data_sources=attached_data_sources,
        attached_data_summary=attached_data_summary,
        session_persistence=build_run_state_store(project.id),
        context_window=await _resolve_effective_context_window(
            binding=model.binding,
            session=session,
            project_id=project.id,
            log=log,
        ),
    )


async def record_session_token_usage(
    *,
    token_delta: tuple[int, int],
    session_id: str,
    project_id: str,
    run_id: str | None,
    chat_session_service: IChatSessionProtocol | None,
    token_usage_service: ChatSessionTokenUsageDataService | None,
    last_turn_tokens_inbound: int | None = None,
    last_turn_tokens_outbound: int | None = None,
    last_turn_cache_read_tokens: int | None = None,
    cache_read_delta: int = 0,
    context_tokens: int | None = None,
    logger_: logging.Logger | None = None,
) -> None:
    """Record a turn's neutral event usage onto cumulative session totals.

    ``token_delta`` is the sum of ``run_completed`` usage reported by the
    runtime during this turn (coordinator and sub-agents). The previous
    session totals are loaded so the new cumulative values and the time-series
    delta stay consistent. ``last_turn_tokens_*``, ``last_turn_cache_read_tokens``,
    and ``context_tokens`` describe the coordinator's root run for session-detail
    displays (sub-agents carry their own contexts and usage) and are left
    untouched when not reported.
    """
    log = logger_ or logger
    try:
        delta_inbound, delta_outbound = token_delta

        # Get previous cumulative totals for delta calculation
        # NOTE: This read-then-write pattern has a theoretical race condition
        # if two requests process the same session concurrently. The validation
        # in record_token_usage_delta_async will detect and skip negative deltas,
        # but one request's delta may be lost. A complete fix would require
        # row-level locking (SELECT FOR UPDATE) or an atomic read-write operation.
        previous_inbound = 0
        previous_outbound = 0
        previous_cache_read = 0
        session_model_selection_id = None
        if chat_session_service is not None:
            try:
                previous_session = await chat_session_service.get_session(session_id)
                if previous_session is not None:
                    previous_inbound = previous_session.tokens_inbound or 0
                    previous_outbound = previous_session.tokens_outbound or 0
                    previous_cache_read = previous_session.cache_read_tokens or 0
                    session_model_selection_id = previous_session.model_selection_id
            except Exception as exc:
                log.warning("Failed to get previous session for delta calculation: %s", exc)

        tokens_inbound = previous_inbound + delta_inbound
        tokens_outbound = previous_outbound + delta_outbound
        cache_read_tokens = previous_cache_read + cache_read_delta

        # Record time-series entry with delta
        if token_usage_service is not None:
            try:
                await token_usage_service.record_token_usage_delta_async(
                    chat_session_id=session_id,
                    project_id=project_id,
                    previous_inbound=previous_inbound,
                    previous_outbound=previous_outbound,
                    current_inbound=tokens_inbound,
                    current_outbound=tokens_outbound,
                    model_selection_id=session_model_selection_id,
                    job_run_id=run_id,
                    consumed_at=utc_now(),
                )
            except Exception as exc:
                log.warning("Failed to record token usage time-series entry: %s", exc)

        # Update cumulative totals on the chat session ("backward compatibility"
        # totals; the time-series entry above is the per-row record).
        if chat_session_service is not None:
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
