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
from kontext.common.protocols import ChatSessionServiceProtocol, RuntimeProviderProtocol
from kontext.schema import (
    ChatMessage,
    ChatMessageType,
    ChatRequest,
    ChatSessionModel,
    ChatSessionUsage,
    ChatTextSegment,
    ProjectModel,
    RunEvent,
    RunUsageEventData,
    SessionTitleChangedEventData,
    SimpleRunEvent,
    ToolCall,
)

from ..composition import create_agentic_system
from .artifact_events import build_artifact_stream_events
from .context import (
    build_agent_creation_context,
    record_session_token_usage,
    resolve_run_state_store,
)
from .sessions import load_chat_session
from .title import apply_generated_session_title

logger = logging.getLogger(__name__)


def _usage_scope_key(data: RunUsageEventData) -> str:
    if data.parent_run_id:
        return f"member:{data.parent_run_id}:{data.agent_id or data.agent_name or ''}"
    return "root"


class _SessionUsageTracker:
    """Computes the authoritative cumulative usage snapshot for one streamed turn."""

    def __init__(self, previous: ChatSessionModel | None) -> None:
        self.base_inbound = (getattr(previous, "tokens_inbound", 0) or 0) if previous else 0
        self.base_outbound = (getattr(previous, "tokens_outbound", 0) or 0) if previous else 0
        self.base_cache_read = (getattr(previous, "cache_read_tokens", 0) or 0) if previous else 0
        self.last_turn_inbound = (
            getattr(previous, "last_turn_tokens_inbound", None) if previous else None
        )
        self.last_turn_outbound = (
            getattr(previous, "last_turn_tokens_outbound", None) if previous else None
        )
        self.last_turn_cache_read = (
            getattr(previous, "last_turn_cache_read_tokens", None) if previous else None
        )
        self.context_tokens = getattr(previous, "context_tokens", None) if previous else None
        self.root_call_inbound = 0
        self.root_call_outbound = 0
        self.root_call_cache_read = 0
        self.usage_by_scope: dict[str, list[int]] = {}

    def observe(self, event_type: RunEvent, data: RunUsageEventData) -> None:
        usage = data.usage
        if usage is None:
            return
        key = _usage_scope_key(data)

        if event_type == RunEvent.RUNUSAGE:
            bucket = self.usage_by_scope.setdefault(key, [0, 0, 0])
            bucket[0] += usage.input_tokens or 0
            bucket[1] += usage.output_tokens or 0
            bucket[2] += usage.cache_read_tokens or 0
            if key == "root":
                self.root_call_inbound += usage.input_tokens or 0
                self.root_call_outbound += usage.output_tokens or 0
                self.root_call_cache_read += usage.cache_read_tokens or 0
                self.last_turn_inbound = self.root_call_inbound
                self.last_turn_outbound = self.root_call_outbound
                self.last_turn_cache_read = self.root_call_cache_read
                if usage.input_tokens is not None and usage.output_tokens is not None:
                    self.context_tokens = usage.input_tokens + usage.output_tokens
            return

        completed = [
            usage.input_tokens or 0,
            usage.output_tokens or 0,
            usage.cache_read_tokens or 0,
        ]
        existing = self.usage_by_scope.get(key)
        if existing is None:
            self.usage_by_scope[key] = completed
        else:
            self.usage_by_scope[key] = [
                max(existing[0], completed[0]),
                max(existing[1], completed[1]),
                max(existing[2], completed[2]),
            ]

        if key != "root":
            return
        if usage.input_tokens is not None:
            self.last_turn_inbound = usage.input_tokens
        if usage.output_tokens is not None:
            self.last_turn_outbound = usage.output_tokens
        if usage.cache_read_tokens is not None:
            self.last_turn_cache_read = usage.cache_read_tokens
        if usage.context_tokens is not None:
            self.context_tokens = usage.context_tokens

    def totals(self) -> tuple[int, int, int]:
        return (
            sum(bucket[0] for bucket in self.usage_by_scope.values()),
            sum(bucket[1] for bucket in self.usage_by_scope.values()),
            sum(bucket[2] for bucket in self.usage_by_scope.values()),
        )

    def snapshot(self, title_usage: ModelUsage | None = None) -> ChatSessionUsage:
        total_inbound, total_outbound, total_cache_read = self.totals()
        title_inbound = title_usage.input_tokens if title_usage else 0
        title_outbound = title_usage.output_tokens if title_usage else 0
        title_cache_read = (title_usage.cache_read_tokens or 0) if title_usage else 0
        return ChatSessionUsage(
            tokens_inbound=self.base_inbound + total_inbound + title_inbound,
            tokens_outbound=self.base_outbound + total_outbound + title_outbound,
            cache_read_tokens=self.base_cache_read + total_cache_read + title_cache_read,
            last_turn_tokens_inbound=self.last_turn_inbound,
            last_turn_tokens_outbound=self.last_turn_outbound,
            last_turn_cache_read_tokens=self.last_turn_cache_read,
            context_tokens=self.context_tokens,
        )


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
    chat_session_service: ChatSessionServiceProtocol | None = None,
    runtime_provider: RuntimeProviderProtocol | None = None,
) -> AsyncGenerator[str, None]:
    agent.bind_current_execution_run_id(current_execution_run_id)
    known_artifact_ids: set[str] = set()
    previous_session: ChatSessionModel | None = None
    previous_totals: tuple[int, int, int] | None = None
    if session_id and chat_session_service is not None:
        try:
            session_artifacts = await chat_session_service.list_artifacts(session_id)
            known_artifact_ids = {str(artifact.artifact_id) for artifact in session_artifacts}
        except Exception as exc:
            logger.warning("Failed to load initial artifact state for chat stream: %s", exc)
    if session_id and chat_session_service is not None:
        try:
            previous_session = await load_chat_session(
                chat_session_id=session_id,
                chat_session_service=chat_session_service,
            )
            previous_totals = (
                (getattr(previous_session, "tokens_inbound", 0) or 0) if previous_session else 0,
                (getattr(previous_session, "tokens_outbound", 0) or 0) if previous_session else 0,
                (getattr(previous_session, "cache_read_tokens", 0) or 0) if previous_session else 0,
            )
        except Exception as exc:
            logger.warning("Failed to load previous session token usage: %s", exc)

    usage_tracker = _SessionUsageTracker(previous_session)
    publish_usage = session_id is not None and previous_totals is not None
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

            if event.event_type in (RunEvent.RUNUSAGE, RunEvent.RUNCOMPLETED):
                event_data = getattr(event, "event_data", None)
                event_root = getattr(event_data, "root", None)
                if isinstance(event_root, RunUsageEventData):
                    usage_tracker.observe(event.event_type, event_root)
                    if publish_usage:
                        event_root.session_usage = usage_tracker.snapshot()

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
                    runtime_provider, session_id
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

    if session_id and project_id and (usage_tracker.usage_by_scope or title_usage is not None):
        total_inbound, total_outbound, total_cache_read = usage_tracker.totals()
        try:
            await record_session_token_usage(
                token_delta=(
                    total_inbound + title_inbound,
                    total_outbound + title_outbound,
                ),
                previous_totals=previous_totals,
                session_id=session_id,
                run_id=run_id,
                chat_session_service=chat_session_service,
                model_selection_id=(
                    getattr(previous_session, "model_selection_id", None)
                    if previous_session
                    else None
                ),
                last_turn_tokens_inbound=usage_tracker.last_turn_inbound,
                last_turn_tokens_outbound=usage_tracker.last_turn_outbound,
                last_turn_cache_read_tokens=usage_tracker.last_turn_cache_read,
                cache_read_delta=total_cache_read + title_cache_read,
                context_tokens=usage_tracker.context_tokens,
                logger_=logger,
            )
        except Exception as exc:
            logger.error("Failed to update token usage: %s", exc)

    if title_event is not None:
        if publish_usage:
            event_data = getattr(title_event, "event_data", None)
            event_root = getattr(event_data, "root", None)
            if isinstance(event_root, SessionTitleChangedEventData):
                event_root.session_usage = usage_tracker.snapshot(title_usage)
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
    return await create_agentic_system(context=context)


async def load_session_messages(
    chat_request: ChatRequest,
    runtime_provider: RuntimeProviderProtocol,
) -> list[ChatMessage]:
    """Read persisted chat messages from the provider-owned run-state store.

    History is platform-owned (wire ``ChatMessage`` snapshots), so loading it
    requires no agent materialization and no model-runtime resolution.
    """
    session_id = str(chat_request.session_id) if chat_request.session_id else None
    if not session_id:
        return []
    store = resolve_run_state_store(runtime_provider)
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


async def _load_stored_exchange_text(
    runtime_provider: RuntimeProviderProtocol | None,
    session_id: str,
) -> tuple[str, str]:
    """Recover the first user message and latest assistant text from history.

    Resumed turns stream an empty user message, so the title transcript for a
    first reply completed after a pause comes from the persisted snapshot.
    """
    if runtime_provider is None:
        logger.warning(
            "Failed to load stored messages for session title: runtime provider unavailable"
        )
        return "", ""
    try:
        store = resolve_run_state_store(runtime_provider)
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
