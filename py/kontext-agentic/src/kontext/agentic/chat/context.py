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
from kontext.data import AgentRunStateDataService, ChatSessionDataService
from kontext.llm import (
    resolve_context_window,
    resolve_default_model_selection,
    resolve_model_selection,
)

from ..utils import AgentConfigBuilder
from .attachments import (
    build_attached_data_sources,
    build_attached_data_summary,
)
from .errors import ChatServiceError
from .model_runtime import build_model_runtime
from .sessions import load_chat_session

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
    """Resolve the chat session from the request via the runtime provider."""
    if not chat_request.session_id:
        return None
    try:
        return await load_chat_session(
            chat_session_id=chat_request.session_id,
            project_id=chat_request.project_id,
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
        context_window=resolve_context_window(model.binding),
    )


async def record_session_token_usage(
    *,
    token_delta: tuple[int, int],
    session_id: str,
    project_id: str,
    run_id: str | None,
    chat_session_service: IChatSessionProtocol | None,
    token_usage_service: ChatSessionTokenUsageDataService | None,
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
    is unavailable, it is re-resolved here and persistence is skipped when that
    still fails, rather than overwriting stored totals from a zero baseline.
    """
    log = logger_ or logger
    try:
        if previous_totals is None:
            try:
                previous_session = await load_chat_session(
                    chat_session_id=session_id,
                    project_id=project_id,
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
                    model_selection_id=model_selection_id,
                    job_run_id=run_id,
                    consumed_at=utc_now(),
                )
            except Exception as exc:
                log.warning("Failed to record token usage time-series entry: %s", exc)

        # Update cumulative totals on the chat session.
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
