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
from kontext.common.contracts import ModelUsage
from kontext.common.protocols import IChatSessionProtocol, RuntimeProviderProtocol
from kontext.data import ChatSessionTokenUsageDataService
from kontext.schema import (
    ChatMessage,
    ChatMessageType,
    ChatRequest,
    ChatSessionModel,
    ChatTextSegment,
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
from .title import apply_generated_session_title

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
    call_usage_inbound = 0
    call_usage_outbound = 0
    call_usage_cache_read = 0
    root_call_usage_inbound = 0
    root_call_usage_outbound = 0
    root_call_cache_read = 0
    root_call_context_tokens: int | None = None
    saw_call_usage = False
    saw_root_call_usage = False
    saw_pause = False
    saw_error = False
    assistant_text_parts: list[str] = []
    try:
        async for event in agent.stream_response(
            message,
            session_id=session_id,
            options=StreamOptions(
                tool_outputs=tool_outputs,
                run_id=run_id,
                emit_tool_call_events=emit_tool_call_events,
            ),
        ):
            if event.event_type == RunEvent.CONTENTDELTA and event.content:
                assistant_text_parts.append(event.content)
            elif event.event_type == RunEvent.RUNPAUSED:
                saw_pause = True
            elif event.event_type == RunEvent.RUNERROR:
                saw_error = True

            if event.event_type == RunEvent.RUNUSAGE:
                event_data = getattr(event, "event_data", None)
                event_root = getattr(event_data, "root", None)
                if isinstance(event_root, RunUsageEventData) and event_root.usage:
                    usage = event_root.usage
                    saw_call_usage = True
                    call_usage_inbound += usage.input_tokens or 0
                    call_usage_outbound += usage.output_tokens or 0
                    call_usage_cache_read += usage.cache_read_tokens or 0
                    if not event_root.parent_run_id:
                        saw_root_call_usage = True
                        root_call_usage_inbound += usage.input_tokens or 0
                        root_call_usage_outbound += usage.output_tokens or 0
                        root_call_cache_read += usage.cache_read_tokens or 0
                        if usage.input_tokens or usage.output_tokens:
                            root_call_context_tokens = (usage.input_tokens or 0) + (
                                usage.output_tokens or 0
                            )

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
        saw_error = True
        logger.exception("Chat stream pipeline error; emitting terminal run error")
        yield (
            SimpleRunEvent(
                event_type=RunEvent.RUNERROR,
                error_details="Chat stream interrupted; see server logs for details",
            ).model_dump_json(by_alias=True, exclude_none=True, ensure_ascii=True)
            + "\n"
        )

    title_event: SimpleRunEvent | None = None
    title_usage: ModelUsage | None = None
    if session_id and chat_session_service is not None and not saw_pause and not saw_error:
        try:
            user_text = message.strip()
            assistant_text = "".join(assistant_text_parts).strip()
            if project_id and (not user_text or not assistant_text):
                stored_user, stored_assistant = await _load_stored_exchange_text(
                    project_id, session_id
                )
                user_text = user_text or stored_user
                assistant_text = assistant_text or stored_assistant
            title_event, title_usage = await apply_generated_session_title(
                model_client=agent.model_client,
                chat_session_service=chat_session_service,
                session_id=session_id,
                user_id=user_id,
                user_message=user_text,
                assistant_message=assistant_text,
            )
        except Exception as exc:
            logger.warning("Failed to generate session title: %s", exc)

    title_inbound = title_usage.input_tokens if title_usage else 0
    title_outbound = title_usage.output_tokens if title_usage else 0
    title_cache_read = (title_usage.cache_read_tokens or 0) if title_usage else 0

    if session_id and project_id and (saw_turn_usage or saw_call_usage or title_usage is not None):
        if saw_turn_usage:
            total_inbound = turn_usage_inbound
            total_outbound = turn_usage_outbound
            total_cache_read = turn_usage_cache_read
        else:
            total_inbound = call_usage_inbound
            total_outbound = call_usage_outbound
            total_cache_read = call_usage_cache_read
        if saw_root_usage:
            root_inbound: int | None = root_turn_usage_inbound
            root_outbound: int | None = root_turn_usage_outbound
            root_cache: int | None = root_turn_cache_read
            context_tokens: int | None = root_context_tokens
        elif saw_root_call_usage:
            root_inbound = root_call_usage_inbound
            root_outbound = root_call_usage_outbound
            root_cache = root_call_cache_read
            context_tokens = root_call_context_tokens
        else:
            root_inbound = None
            root_outbound = None
            root_cache = None
            context_tokens = None
        try:
            await record_session_token_usage(
                token_delta=(
                    total_inbound + title_inbound,
                    total_outbound + title_outbound,
                ),
                session_id=session_id,
                project_id=project_id,
                run_id=run_id,
                chat_session_service=chat_session_service,
                token_usage_service=token_usage_service,
                last_turn_tokens_inbound=root_inbound,
                last_turn_tokens_outbound=root_outbound,
                last_turn_cache_read_tokens=root_cache,
                cache_read_delta=total_cache_read + title_cache_read,
                context_tokens=context_tokens,
                logger_=logger,
            )
        except Exception as exc:
            logger.error("Failed to update token usage: %s", exc)

    if title_event is not None:
        yield (
            title_event.model_dump_json(by_alias=True, exclude_none=True, ensure_ascii=True) + "\n"
        )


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


def _chat_message_text(message: ChatMessage) -> str:
    parts: list[str] = []
    for segment in message.segments:
        root = segment.root
        if isinstance(root, ChatTextSegment) and root.content:
            parts.append(root.content)
    return "\n".join(parts).strip()


async def _load_stored_exchange_text(project_id: str, session_id: str) -> tuple[str, str]:
    """Recover the first user message and latest assistant text from history.

    Resumed turns stream an empty user message, so the title transcript for a
    first reply completed after a pause comes from the persisted snapshot.
    """
    try:
        store = build_run_state_store(project_id)
        records = await store.list_messages(session_id)
    except Exception as exc:
        logger.warning("Failed to load stored messages for session title: %s", exc)
        return "", ""

    user_text = ""
    assistant_text = ""
    for record in records:
        try:
            stored_message = ChatMessage.model_validate_json(record.message_json)
        except Exception:
            continue
        text = _chat_message_text(stored_message)
        if not text:
            continue
        if stored_message.type == ChatMessageType.USER and not user_text:
            user_text = text
        elif stored_message.type == ChatMessageType.ASSISTANT:
            assistant_text = text
    return user_text, assistant_text
