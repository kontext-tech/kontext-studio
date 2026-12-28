"""Chat streaming orchestration shared outside the API transport layer.

The concerns live in sibling modules:

- ``chat.context`` — context assembly + token-usage accounting
- ``composition`` — blueprint resolution and runtime creation
- ``chat.artifact_events`` — artifact event interception
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from kontext.agentic.core import StreamOptions, get_tool_call_client_policy
from kontext.agentic.core.runtime import AgentRuntime
from kontext.common.protocols import IChatSessionProtocol, RuntimeProviderProtocol
from kontext.data import ChatSessionTokenUsageDataService
from kontext.schema import (
    ChatMessage,
    ChatMessageType,
    ChatRequest,
    ChatSessionModel,
    ProjectModel,
    RunEvent,
    RunUsageEventData,
    SimpleRunEvent,
    ToolCall,
)

from ..composition import create_agentic_system
from .artifact_events import build_artifact_stream_events
from .context import (
    build_agent_creation_context,
    build_run_state_store,
    record_session_token_usage,
)

logger = logging.getLogger(__name__)


async def stream_agent_response(
    agent: AgentRuntime,
    message: str,
    session_id: str | None = None,
    user_id: str | None = None,
    project_id: str | None = None,
    *,
    emit_tool_call_events: bool = True,
    tool_outputs: list[ToolCall] | None = None,
    run_id: str | None = None,
    current_execution_run_id: str | None = None,
    chat_session_service: IChatSessionProtocol | None = None,
    token_usage_service: ChatSessionTokenUsageDataService | None = None,
) -> AsyncGenerator[str, None]:
    agent.bind_current_execution_run_id(current_execution_run_id)
    known_artifact_ids: set[str] = set()
    if session_id and chat_session_service is not None:
        try:
            session_artifacts = await chat_session_service.list_artifacts(session_id)
            known_artifact_ids = {str(artifact.artifact_id) for artifact in session_artifacts}
        except Exception as exc:
            logger.warning("Failed to load initial artifact state for chat stream: %s", exc)

    turn_usage_inbound = 0
    turn_usage_outbound = 0
    turn_usage_cache_read = 0
    root_turn_usage_inbound = 0
    root_turn_usage_outbound = 0
    root_turn_cache_read = 0
    root_context_tokens: int | None = None
    saw_turn_usage = False
    saw_root_usage = False
    try:
        async for event in agent.stream_response(
            message,
            session_id=session_id,
            user_id=user_id,
            options=StreamOptions(
                tool_outputs=tool_outputs,
                run_id=run_id,
                emit_tool_call_events=emit_tool_call_events,
            ),
        ):
            if event.event_type == RunEvent.RUNCOMPLETED:
                event_data = getattr(event, "event_data", None)
                event_root = getattr(event_data, "root", None)
                if isinstance(event_root, RunUsageEventData) and event_root.usage:
                    usage = event_root.usage
                    saw_turn_usage = True
                    turn_usage_inbound += usage.input_tokens or 0
                    turn_usage_outbound += usage.output_tokens or 0
                    turn_usage_cache_read += usage.cache_read_tokens or 0
                    # Delegated members report their own completion events and
                    # separate contexts; only the coordinator's root run owns
                    # the session's last-turn and context-window figures.
                    if not event_root.parent_run_id:
                        saw_root_usage = True
                        root_turn_usage_inbound += usage.input_tokens or 0
                        root_turn_usage_outbound += usage.output_tokens or 0
                        root_turn_cache_read += usage.cache_read_tokens or 0
                        if usage.context_tokens is not None:
                            root_context_tokens = usage.context_tokens

            yield (
                event.model_dump_json(by_alias=True, exclude_none=True, ensure_ascii=True) + "\n"
            )

            if event.event_type != RunEvent.TOOLCALLCOMPLETED:
                continue

            event_data = getattr(event, "event_data", None)
            tool_call = getattr(getattr(event_data, "root", event_data), "tool", None)
            if tool_call is None:
                continue

            if chat_session_service is None or session_id is None:
                continue

            # Artifact enrichment must never take the chat response down:
            # an exception here would truncate the chunked HTTP response
            # (the browser surfaces it as ERR_INCOMPLETE_CHUNKED_ENCODING)
            # while the agent work continues server-side.
            try:
                artifact_events = await build_artifact_stream_events(
                    session_id=session_id,
                    tool_call=tool_call,
                    chat_session_service=chat_session_service,
                    known_artifact_ids=known_artifact_ids,
                )
            except Exception:
                logger.exception(
                    "Failed to build artifact stream events for tool call %s; "
                    "continuing without artifact enrichment",
                    getattr(tool_call, "tool_call_id", None),
                )
                continue

            for artifact_event in artifact_events:
                yield (
                    artifact_event.model_dump_json(
                        by_alias=True,
                        exclude_none=True,
                        ensure_ascii=True,
                    )
                    + "\n"
                )
    except Exception:
        # The agent itself reports failures through the stream (run_error), so
        # anything escaping here is a bug in the stream plumbing — surface it as
        # a terminal run error event instead of an aborted HTTP response.
        logger.exception("Chat stream pipeline error; emitting terminal run error")
        yield (
            SimpleRunEvent(
                event_type=RunEvent.RUNERROR,
                error_details="Chat stream interrupted; see server logs for details",
            ).model_dump_json(by_alias=True, exclude_none=True, ensure_ascii=True)
            + "\n"
        )

    if session_id and project_id and saw_turn_usage:
        try:
            await record_session_token_usage(
                token_delta=(turn_usage_inbound, turn_usage_outbound),
                session_id=session_id,
                project_id=project_id,
                run_id=run_id,
                chat_session_service=chat_session_service,
                token_usage_service=token_usage_service,
                last_turn_tokens_inbound=(root_turn_usage_inbound if saw_root_usage else None),
                last_turn_tokens_outbound=(root_turn_usage_outbound if saw_root_usage else None),
                last_turn_cache_read_tokens=(root_turn_cache_read if saw_root_usage else None),
                cache_read_delta=turn_usage_cache_read,
                context_tokens=root_context_tokens,
                logger_=logger,
            )
        except Exception as exc:
            logger.error("Failed to update token usage: %s", exc)


def resolve_emit_tool_call_events() -> bool:
    """Whether streamed runs should emit tool-call events at all.

    This is the client-visibility policy, not a model/agent config: the policy
    already maps ``off`` to "emit nothing" and every other mode to "emit,
    filtered per tool".
    """
    return get_tool_call_client_policy() != "off"


async def create_agent(
    chat_request: ChatRequest,
    runtime_provider: RuntimeProviderProtocol,
    project: ProjectModel,
    user_id: str | None = None,
    session: ChatSessionModel | None = None,
) -> AgentRuntime:
    context = await build_agent_creation_context(
        chat_request,
        runtime_provider,
        project,
        user_id,
        session,
        logger_=logger,
    )
    return await create_agentic_system(context=context, agent_type=None)


async def load_session_messages(
    chat_request: ChatRequest,
    project: ProjectModel,
) -> list[ChatMessage]:
    """Read persisted chat messages from the platform-owned run-state store.

    History is platform-owned (wire ``ChatMessage`` snapshots), so loading it
    requires no agent materialization and no model-runtime resolution.
    """
    session_id = str(chat_request.session_id) if chat_request.session_id else None
    if not session_id:
        return []
    store = build_run_state_store(project.id)
    records = await store.list_messages(session_id)
    messages = [ChatMessage.model_validate_json(record.message_json) for record in records]
    if messages and messages[0].type == ChatMessageType.SYSTEM:
        messages = messages[1:]
    return messages
