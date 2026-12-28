"""Conversation context assembly and wire snapshot construction."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from kontext.agentic.core.tools import ToolResultParser
from kontext.common.contracts import (
    ModelMessage,
    TextPart,
    ToolCallPart,
    ToolResultPart,
)
from kontext.schema import (
    ChatMessage,
    ChatMessageSegment,
    ChatMessageStatus,
    ChatMessageType,
    ChatTextSegment,
    ChatToolCallSegment,
    RunTokenUsage,
    ToolCallResult,
)

from .state import StateMessage, new_message_id
from .tool_result_sanitize import sanitize_tool_result_content

if TYPE_CHECKING:
    from kontext.common.contracts import AgentConfig

__all__ = [
    "build_model_messages",
    "build_snapshot_messages",
    "build_trace_record",
    "history_runs",
    "last_user_message_index",
    "render_transcript",
]


def last_user_message_index(messages: Sequence[StateMessage]) -> int:
    for index in range(len(messages) - 1, -1, -1):
        if messages[index].message.role == "user":
            return index
    return -1


def history_runs(messages: Sequence[StateMessage]) -> list[list[StateMessage]]:
    """Split history into runs starting at each user message."""
    runs: list[list[StateMessage]] = []
    current: list[StateMessage] = []
    for state_message in messages:
        if state_message.message.role == "user" and current:
            runs.append(current)
            current = []
        current.append(state_message)
    if current:
        runs.append(current)
    return runs


def _trim_history_tool_calls(
    messages: Sequence[StateMessage], limit: int | None
) -> list[StateMessage]:
    if limit is None:
        return list(messages)
    remaining = max(limit, 0)
    allowed_ids: set[str] = set()
    for state_message in reversed(messages):
        message = state_message.message
        if message.role != "assistant":
            continue
        for part in reversed(message.parts):
            if isinstance(part, ToolCallPart) and remaining > 0:
                allowed_ids.add(part.tool_call_id)
                remaining -= 1

    trimmed: list[StateMessage] = []
    for state_message in messages:
        message = state_message.message
        if message.role == "assistant" and any(
            isinstance(part, ToolCallPart) for part in message.parts
        ):
            parts = tuple(
                part
                for part in message.parts
                if not isinstance(part, ToolCallPart) or part.tool_call_id in allowed_ids
            )
            if not parts:
                continue
            provider_state = message.provider_state if len(parts) == len(message.parts) else None
            trimmed.append(
                StateMessage(
                    id=state_message.id,
                    message=ModelMessage(
                        role=message.role, parts=parts, provider_state=provider_state
                    ),
                )
            )
        elif message.role == "tool":
            parts = tuple(
                part
                for part in message.parts
                if not isinstance(part, ToolResultPart) or part.tool_call_id in allowed_ids
            )
            if not parts:
                continue
            trimmed.append(
                StateMessage(
                    id=state_message.id,
                    message=ModelMessage(
                        role=message.role, parts=parts, provider_state=message.provider_state
                    ),
                )
            )
        else:
            trimmed.append(state_message)
    return trimmed


def _sanitize_model_message(message: ModelMessage) -> ModelMessage:
    """Strip UI-only payloads and bound tool results before sending to the model."""
    if message.role != "tool":
        return message
    parts = tuple(
        ToolResultPart(
            tool_call_id=part.tool_call_id,
            tool_name=part.tool_name,
            content=(sanitize_tool_result_content(part.content) if part.content else part.content),
            is_error=part.is_error,
        )
        if isinstance(part, ToolResultPart)
        else part
        for part in message.parts
    )
    return ModelMessage(role=message.role, parts=parts, provider_state=message.provider_state)


def build_model_messages(
    state_messages: Sequence[StateMessage],
    *,
    config: AgentConfig,
    compaction: Mapping[str, object] | None = None,
    rolling_summary: Mapping[str, object] | None = None,
) -> tuple[ModelMessage, ...]:
    """Assemble the model-facing conversation (history window + compaction)."""
    current_start = last_user_message_index(state_messages)
    history = list(state_messages[:current_start]) if current_start > 0 else []
    current = list(state_messages[current_start:]) if current_start >= 0 else list(state_messages)

    folded_count = 0
    summary_text: str | None = None
    if isinstance(compaction, dict) and compaction.get("summary"):
        summary_text = str(compaction["summary"])
        folded = compaction.get("folded_message_count")
        folded_count = folded if isinstance(folded, int) and folded > 0 else 0
    elif isinstance(rolling_summary, dict) and rolling_summary.get("summary"):
        summary_text = str(rolling_summary["summary"])
        covered = rolling_summary.get("covered_message_count")
        folded_count = covered if isinstance(covered, int) and covered > 0 else 0

    folds_current_run = current_start >= 0 and folded_count > current_start
    selected_history: list[StateMessage] = []
    if config.add_history_to_context and not folds_current_run:
        available = history[min(folded_count, len(history)) :]
        if config.num_history_runs is not None:
            runs = history_runs(available)
            keep = max(config.num_history_runs, 0)
            available = [message for run in (runs[-keep:] if keep else []) for message in run]
        selected_history = _trim_history_tool_calls(available, config.max_tool_calls_from_history)

    current_kept = list(current)
    if folds_current_run and current:
        # Mid-turn folding summarizes older steps of the active run while the
        # user request stays verbatim at the head of the run.
        skip_after_user = max(0, folded_count - current_start)
        current_kept = [current[0], *current[skip_after_user:]]

    summary_message = (
        ModelMessage(
            role="user",
            parts=(TextPart(text=f"Summary of earlier conversation:\n{summary_text}"),),
        )
        if summary_text
        else None
    )

    result: list[ModelMessage] = []
    if summary_message is not None and not folds_current_run:
        result.append(summary_message)
    result.extend(_sanitize_model_message(m.message) for m in selected_history)
    if folds_current_run and current_kept:
        result.append(_sanitize_model_message(current_kept[0].message))
        if summary_message is not None:
            result.append(summary_message)
        result.extend(_sanitize_model_message(m.message) for m in current_kept[1:])
    else:
        result.extend(_sanitize_model_message(m.message) for m in current_kept)
    return tuple(result)


def render_transcript(messages: Sequence[StateMessage]) -> str:
    """Flatten folded messages into a plain transcript for summarization."""
    lines: list[str] = []
    for state_message in messages:
        message = state_message.message
        text = "".join(part.text for part in message.parts if isinstance(part, TextPart))
        if message.role == "user":
            if text:
                lines.append(f"User: {text}")
        elif message.role == "assistant":
            if text:
                lines.append(f"Assistant: {text}")
            for part in message.parts:
                if isinstance(part, ToolCallPart):
                    lines.append(f"Assistant called tool {part.tool_name} with {part.arguments}")
        elif message.role == "tool":
            for part in message.parts:
                if isinstance(part, ToolResultPart):
                    content = sanitize_tool_result_content(part.content)
                    lines.append(f"Tool {part.tool_name} result: {content}")
    return "\n".join(lines)


def _tool_result_map(
    messages: Sequence[StateMessage],
) -> dict[str, ToolResultPart]:
    results: dict[str, ToolResultPart] = {}
    for state_message in messages:
        if state_message.message.role != "tool":
            continue
        for part in state_message.message.parts:
            if isinstance(part, ToolResultPart) and part.tool_call_id:
                results[part.tool_call_id] = part
    return results


def _converted_tool_segments(
    *,
    part: ToolCallPart,
    result_part: ToolResultPart | None,
    tool_parser: ToolResultParser,
    session_id: str | None,
) -> list[ChatMessageSegment]:
    result_arg: ToolCallResult | None = None
    tool_call_error: str | None = None
    if result_part is not None:
        if result_part.is_error:
            tool_call_error = result_part.content or "Tool call failed"
        if result_part.content:
            result_arg = ToolCallResult(root=result_part.content)
    return tool_parser.convert_tool_to_segments(
        tool_name=part.tool_name,
        tool_args=part.arguments,
        result=result_arg,
        tool_call_id=part.tool_call_id,
        tool_call_error=tool_call_error,
        session_id=session_id,
    )


def _with_parent_id(segment: ChatMessageSegment, parent_id: str | None) -> ChatMessageSegment:
    if not parent_id:
        return segment
    root = segment.root
    if getattr(root, "parent_id", None) is not None:
        return segment
    return ChatMessageSegment(root.model_copy(update={"parent_id": parent_id}))


def build_snapshot_messages(
    *,
    state_messages: Sequence[StateMessage],
    traces: Mapping[str, Mapping[str, object]],
    system_instructions: str | None,
    tool_parser: ToolResultParser,
    session_id: str | None,
) -> list[ChatMessage]:
    """Build the wire-shaped conversation snapshot persisted for history reads."""
    tool_results = _tool_result_map(state_messages)
    raw_messages: list[ChatMessage] = []
    if system_instructions:
        raw_messages.append(
            ChatMessage(
                id=new_message_id(),
                type=ChatMessageType.SYSTEM,
                status=ChatMessageStatus.COMPLETED,
                segments=[
                    ChatMessageSegment(
                        ChatTextSegment(segment_type="text", content=system_instructions)
                    )
                ],
            )
        )

    for state_message in state_messages:
        message = state_message.message
        if message.role == "tool":
            continue
        message_type = ChatMessageType.USER if message.role == "user" else ChatMessageType.ASSISTANT
        segments: list[ChatMessageSegment] = []
        text = "".join(part.text for part in message.parts if isinstance(part, TextPart))
        if text:
            segments.append(ChatMessageSegment(ChatTextSegment(segment_type="text", content=text)))
        if message.role == "assistant":
            for part in message.parts:
                if not isinstance(part, ToolCallPart):
                    continue
                result_part = tool_results.get(part.tool_call_id)
                tool_segments = _converted_tool_segments(
                    part=part,
                    result_part=result_part,
                    tool_parser=tool_parser,
                    session_id=session_id,
                )
                trace = traces.get(part.tool_call_id) if part.tool_call_id else None
                if isinstance(trace, dict):
                    tool_segments = _embed_trace(tool_segments, trace, part.tool_call_id)
                segments.extend(tool_segments)
        raw_messages.append(
            ChatMessage(
                id=state_message.id,
                type=message_type,
                status=ChatMessageStatus.COMPLETED,
                segments=segments,
            )
        )

    merged: list[ChatMessage] = []
    for chat_message in raw_messages:
        if (
            merged
            and chat_message.type == ChatMessageType.ASSISTANT
            and merged[-1].type == ChatMessageType.ASSISTANT
        ):
            previous = merged[-1]
            merged[-1] = previous.model_copy(
                update={"segments": [*previous.segments, *chat_message.segments]}
            )
        else:
            merged.append(chat_message)
    return merged


def _embed_trace(
    tool_segments: list[ChatMessageSegment],
    trace: Mapping[str, object],
    delegation_call_id: str,
) -> list[ChatMessageSegment]:
    usage: RunTokenUsage | None = None
    raw_usage = trace.get("usage")
    if isinstance(raw_usage, dict):
        try:
            usage = RunTokenUsage.model_validate(raw_usage)
        except Exception:
            usage = None
    agent_name = trace.get("agent_name")
    nested: list[ChatMessageSegment] = []
    raw_segments = trace.get("segments")
    for raw_segment in raw_segments if isinstance(raw_segments, (list, tuple)) else ():
        if not isinstance(raw_segment, dict):
            continue
        try:
            nested.append(ChatMessageSegment.model_validate(raw_segment))
        except Exception:
            continue

    enriched: list[ChatMessageSegment] = []
    for segment in tool_segments:
        root = segment.root
        if isinstance(root, ChatToolCallSegment) and root.tool_call_id == delegation_call_id:
            updates: dict[str, object] = {}
            if usage is not None and root.usage is None:
                updates["usage"] = usage
            if agent_name and root.agent_name is None:
                updates["agent_name"] = str(agent_name)
            if updates:
                segment = ChatMessageSegment(root.model_copy(update=updates))
        enriched.append(segment)
    return [*enriched, *nested]


def build_trace_record(
    *,
    agent_name: str | None,
    agent_id: str | None,
    usage: RunTokenUsage | None,
    messages: Sequence[StateMessage],
    tool_parser: ToolResultParser,
    parent_id: str,
    session_id: str | None,
) -> dict[str, object]:
    """Serialize a delegated member run's trace for the state document."""
    tool_results = _tool_result_map(messages)
    segments: list[ChatMessageSegment] = []
    for state_message in messages:
        message = state_message.message
        if message.role != "assistant":
            continue
        text = "".join(part.text for part in message.parts if isinstance(part, TextPart))
        if text:
            segments.append(
                ChatMessageSegment(
                    ChatTextSegment(segment_type="text", content=text, parent_id=parent_id)
                )
            )
        for part in message.parts:
            if not isinstance(part, ToolCallPart):
                continue
            converted = _converted_tool_segments(
                part=part,
                result_part=tool_results.get(part.tool_call_id),
                tool_parser=tool_parser,
                session_id=session_id,
            )
            segments.extend(_with_parent_id(segment, parent_id) for segment in converted)
    return {
        "agent_name": agent_name,
        "agent_id": agent_id,
        "usage": usage.model_dump(mode="json", exclude_none=True) if usage is not None else None,
        "segments": [segment.model_dump(mode="json", exclude_none=True) for segment in segments],
    }
