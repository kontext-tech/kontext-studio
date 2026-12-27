"""Agno persisted sessions -> neutral `ChatMessage` conversion."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby
from typing import Any

from agno.agent import Message
from agno.session.team import TeamSession
from kontext.agent.tools import ToolRegistry, ToolResultParser
from kontext.common.constants import is_delegation_tool_name
from kontext.schema import (
    ChatMessage as SchemaChatMessage,
)
from kontext.schema import (
    ChatMessageSegment,
    ChatMessageStatus,
    ChatMessageType,
    ChatTextSegment,
    ChatToolCallSegment,
    RunTokenUsage,
    ToolCall,
    ToolCallResult,
)

from .storage import COMPACTIONS_KEY
from .usage import run_token_usage_from_metrics


def _tool_call_identity(tc: Any) -> tuple[str | None, str | None, Any]:
    """Return (id, name, raw args) for Agno object or historical dict tool calls."""
    if isinstance(tc, dict):
        tc_id = tc.get("id")
        function = tc.get("function", {})
    else:
        tc_id = getattr(tc, "id", None)
        function = getattr(tc, "function", {})

    if isinstance(function, dict):
        tool_name = function.get("name")
        args = function.get("arguments")
    else:
        tool_name = getattr(function, "name", None)
        args = getattr(function, "arguments", None)

    return (
        str(tc_id) if tc_id else None,
        str(tool_name) if tool_name else None,
        args,
    )


def _parse_tool_call(tc: Any) -> tuple[str | None, str | None, dict[str, Any] | None]:
    tc_id, tool_name, args = _tool_call_identity(tc)
    if isinstance(args, str) and args.strip():
        with contextlib.suppress(Exception):
            args = json.loads(args)
    return tc_id, tool_name, args if isinstance(args, dict) else None


def _collect_tool_results(agno_messages: Sequence[Message]) -> dict[str, ToolCall]:
    tool_results: dict[str, ToolCall] = {}
    for msg in agno_messages:
        if msg.role == "tool" and msg.tool_call_id:
            raw_error = getattr(msg, "tool_call_error", None)
            if isinstance(raw_error, str) and raw_error:
                tool_error = raw_error
            elif raw_error:
                tool_error = msg.get_content_string() or "Tool call failed"
            else:
                tool_error = None
            tool_results[str(msg.tool_call_id)] = ToolCall(
                tool_call_id=str(msg.tool_call_id),
                result=ToolCallResult(root=msg.get_content_string()),
                tool_call_error=tool_error,
            )
    return tool_results


@dataclass(frozen=True)
class SubAgentTrace:
    """Persisted trace of one delegated member run."""

    agent_name: str | None = None
    usage: RunTokenUsage | None = None
    segments: tuple[ChatMessageSegment, ...] = ()


def with_parent_id(segment: ChatMessageSegment, parent_id: str | None) -> ChatMessageSegment:
    if not parent_id:
        return segment
    root = segment.root
    if getattr(root, "parent_id", None) is not None:
        return segment
    return ChatMessageSegment(root.model_copy(update={"parent_id": parent_id}))


def _message_segments(
    msg: Message,
    tool_results: Mapping[str, ToolCall],
    tool_parser: ToolResultParser,
    *,
    session_id: str | None,
    parent_id: str | None = None,
) -> list[ChatMessageSegment]:
    segments: list[ChatMessageSegment] = []
    content = msg.get_content_string()
    if content:
        segments.append(
            ChatMessageSegment(
                ChatTextSegment(segment_type="text", content=content, parent_id=parent_id)
            )
        )

    if msg.tool_calls:
        for tc in msg.tool_calls:
            tc_id, tool_name, args = _parse_tool_call(tc)
            result_info = tool_results.get(tc_id) if tc_id else None

            tool_segments = tool_parser.convert_tool_to_segments(
                tool_name=tool_name,
                tool_args=args,
                result=result_info.result if result_info else None,
                tool_call_id=tc_id,
                tool_call_error=result_info.tool_call_error if result_info else None,
                session_id=session_id,
            )
            segments.extend(with_parent_id(seg, parent_id) for seg in tool_segments)
    return segments


def agno_messages_to_chat_messages(
    agno_messages: list[Message],
    *,
    registry: ToolRegistry | None = None,
    session_id: str | None = None,
) -> list[SchemaChatMessage]:
    """Convert Agno messages to frontend-compatible ChatMessage objects.

    Segments are the schema's discriminated union (`segmentType`): text, toolCall,
    error, object, reasoning. Tool-role messages are merged into the assistant
    tool-call segments that issued them, and consecutive assistant messages are
    grouped into one so a tool call and its follow-up text render as a message.
    """
    chat_messages: list[SchemaChatMessage] = []
    tool_parser = ToolResultParser(registry=registry)
    tool_results = _collect_tool_results(agno_messages)

    raw_messages: list[SchemaChatMessage] = []

    for msg in agno_messages:
        # Skip tool messages as they are merged into assistant messages
        if msg.role == "tool":
            continue

        # Map role to ChatMessageType
        if msg.role == "user":
            msg_type = ChatMessageType.USER
        elif msg.role == "assistant":
            msg_type = ChatMessageType.ASSISTANT
        else:
            msg_type = ChatMessageType.SYSTEM

        segments = _message_segments(
            msg,
            tool_results,
            tool_parser,
            session_id=session_id,
        )

        raw_messages.append(
            SchemaChatMessage(
                id=msg.id, type=msg_type, status=ChatMessageStatus.COMPLETED, segments=segments
            )
        )

    # Grouping logic: merge consecutive assistant messages
    for msg_type, group in groupby(raw_messages, key=lambda m: m.type):
        if msg_type == ChatMessageType.ASSISTANT:
            group_list = list(group)
            merged_msg = group_list[0]
            for other_msg in group_list[1:]:
                merged_msg.segments.extend(other_msg.segments)
            chat_messages.append(merged_msg)
        else:
            chat_messages.extend(group)

    return chat_messages


def sub_agent_trace_from_member_run(
    member_run: Any,
    *,
    registry: ToolRegistry | None = None,
    tool_parser: ToolResultParser | None = None,
    session_id: str | None = None,
    parent_id: str | None = None,
) -> SubAgentTrace:
    """Build a delegated-run trace from a member's Agno run output."""
    tool_parser = tool_parser or ToolResultParser(registry=registry)
    messages: list[Message] = list(getattr(member_run, "messages", None) or [])
    tool_results = _collect_tool_results(messages)
    segments: list[ChatMessageSegment] = []
    for msg in messages:
        if getattr(msg, "role", None) != "assistant":
            continue
        segments.extend(
            _message_segments(
                msg,
                tool_results,
                tool_parser,
                session_id=session_id,
                parent_id=parent_id,
            )
        )
    return SubAgentTrace(
        agent_name=getattr(member_run, "agent_name", None),
        usage=run_token_usage_from_metrics(getattr(member_run, "metrics", None), messages=messages),
        segments=tuple(segments),
    )


def serialize_sub_agent_trace(
    trace: SubAgentTrace, *, member_session_id: str | None = None
) -> dict[str, Any]:
    """Serialize a delegated-run trace for the harness blob."""
    return {
        "member_session_id": member_session_id,
        "agent_name": trace.agent_name,
        "usage": trace.usage.model_dump_json() if trace.usage is not None else None,
        "segments": [segment.model_dump_json() for segment in trace.segments],
    }


def sub_agent_trace_from_record(record: Mapping[str, Any]) -> SubAgentTrace:
    """Rehydrate a serialized delegated-run trace record.

    A record may be empty (a delegation that failed before producing output);
    it is still returned so records stay aligned with delegation calls.
    """
    segments: list[ChatMessageSegment] = []
    for raw_segment in record.get("segments") or []:
        if not isinstance(raw_segment, str):
            continue
        with contextlib.suppress(Exception):
            segments.append(ChatMessageSegment.model_validate_json(raw_segment))
    usage: RunTokenUsage | None = None
    raw_usage = record.get("usage")
    if isinstance(raw_usage, str):
        with contextlib.suppress(Exception):
            usage = RunTokenUsage.model_validate_json(raw_usage)
    agent_name = record.get("agent_name")
    return SubAgentTrace(
        agent_name=str(agent_name) if agent_name else None,
        usage=usage,
        segments=tuple(segments),
    )


def _member_trace(
    member_run: Any,
    *,
    tool_call_id: str,
    tool_parser: ToolResultParser,
    session_id: str | None,
) -> SubAgentTrace:
    trace = sub_agent_trace_from_member_run(
        member_run,
        tool_parser=tool_parser,
        session_id=session_id,
        parent_id=tool_call_id,
    )
    return trace


def _match_member_response(
    member_responses: Sequence[Any],
    used: set[int],
    args: Mapping[str, Any],
) -> int | None:
    member_id = args.get("member_id") or args.get("agent_id")
    if member_id:
        for index, response in enumerate(member_responses):
            if index not in used and str(getattr(response, "agent_id", "")) == str(member_id):
                return index
        return None
    return next((index for index in range(len(member_responses)) if index not in used), None)


def legacy_team_member_traces_from_session(
    session: Any,
    *,
    registry: ToolRegistry | None = None,
    session_id: str | None = None,
) -> dict[str, SubAgentTrace]:
    """Map legacy Agno `Team` session member runs to delegation tool call ids.

    Only historical Team-era blobs reach this path; current sessions record
    delegated traces into the snapshot themselves.
    """
    traces: dict[str, SubAgentTrace] = {}
    tool_parser = ToolResultParser(registry=registry)

    for run in getattr(session, "runs", None) or []:
        if getattr(run, "parent_run_id", None):
            continue
        member_responses = list(getattr(run, "member_responses", None) or [])
        if not member_responses:
            continue

        delegation_calls: list[tuple[str, dict[str, Any]]] = []
        for msg in getattr(run, "messages", None) or []:
            if getattr(msg, "role", None) != "assistant":
                continue
            for tc in getattr(msg, "tool_calls", None) or []:
                tc_id, tool_name, _ = _tool_call_identity(tc)
                if tc_id and is_delegation_tool_name(tool_name):
                    _, _, args = _parse_tool_call(tc)
                    delegation_calls.append((tc_id, args or {}))

        used: set[int] = set()
        for tc_id, args in delegation_calls:
            member_index = _match_member_response(member_responses, used, args)
            if member_index is None:
                continue
            used.add(member_index)
            traces[tc_id] = _member_trace(
                member_responses[member_index],
                tool_call_id=tc_id,
                tool_parser=tool_parser,
                session_id=session_id,
            )

    return traces


def sub_agent_traces_from_harness_state(
    state_json: str | None,
    *,
    registry: ToolRegistry | None = None,
    session_id: str | None = None,
) -> dict[str, SubAgentTrace] | None:
    """Recover member-run traces from a legacy Agno Team session blob."""
    if not state_json:
        return None
    try:
        data = json.loads(state_json)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    data.pop(COMPACTIONS_KEY, None)
    runs = data.get("runs")
    if not isinstance(runs, list) or not runs:
        return None
    has_team_runs = data.get("session_type") == "team" or any(
        isinstance(run, dict) and (run.get("member_responses") or run.get("team_id"))
        for run in runs
    )
    if not has_team_runs:
        return None
    try:
        session = TeamSession.from_dict(data)
    except Exception:
        return None
    return legacy_team_member_traces_from_session(session, registry=registry, session_id=session_id)


def apply_sub_agent_traces(
    messages: list[SchemaChatMessage],
    traces: Mapping[str, SubAgentTrace],
) -> list[SchemaChatMessage]:
    """Attach recovered sub-agent usage and nested segments to delegation calls."""
    if not traces:
        return messages

    result: list[SchemaChatMessage] = []
    for message in messages:
        child_parent_ids = {
            getattr(seg.root, "parent_id", None)
            for seg in message.segments
            if getattr(seg.root, "parent_id", None)
        }
        updated_segments: list[ChatMessageSegment] = []
        changed = False
        for seg in message.segments:
            root = seg.root
            if (
                not isinstance(root, ChatToolCallSegment)
                or not root.tool_call_id
                or root.tool_call_id not in traces
            ):
                updated_segments.append(seg)
                continue

            tool_call_id = root.tool_call_id
            trace = traces[tool_call_id]
            updates: dict[str, Any] = {}
            if trace.usage is not None and root.usage is None:
                updates["usage"] = trace.usage
            if trace.agent_name and root.agent_name is None:
                updates["agent_name"] = trace.agent_name
            if updates:
                seg = ChatMessageSegment(root.model_copy(update=updates))
                changed = True

            updated_segments.append(seg)
            if tool_call_id not in child_parent_ids and trace.segments:
                updated_segments.extend(trace.segments)
                changed = True

        result.append(
            message.model_copy(update={"segments": updated_segments}) if changed else message
        )
    return result
