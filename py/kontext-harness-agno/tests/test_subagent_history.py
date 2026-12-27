"""Delegated-member traces in neutral chat-message history."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from agno.models.message import Message

from kontext.common.constants import is_delegation_tool_name
from kontext.harness.agno.history import (
    SubAgentTrace,
    agno_messages_to_chat_messages,
    apply_sub_agent_traces,
    serialize_sub_agent_trace,
    sub_agent_trace_from_member_run,
    sub_agent_trace_from_record,
)
from kontext.schema import (
    ChatMessage,
    ChatMessageSegment,
    ChatMessageStatus,
    ChatMessageType,
    ChatTextSegment,
    ChatToolCallSegment,
    RunTokenUsage,
    ToolCallStatus,
)


def _tool_call(tc_id: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": tc_id,
        "function": {"name": name, "arguments": json.dumps(args)},
    }


def _member_run() -> SimpleNamespace:
    return SimpleNamespace(
        run_id="member-run-1",
        agent_id="member-sql",
        agent_name="SQL Agent",
        metrics=SimpleNamespace(
            input_tokens=680,
            output_tokens=70,
            total_tokens=750,
            cache_read_tokens=0,
            cache_write_tokens=0,
            reasoning_tokens=0,
            cost=None,
        ),
        messages=[
            Message(role="system", content="member system prompt"),
            Message(role="user", content="member task"),
            Message(
                role="assistant",
                content="",
                tool_calls=[_tool_call("member-tc-1", "execute_sql", {"sql": "select 1"})],
            ),
            Message(
                role="tool",
                content='{"success": true, "message": "ok"}',
                tool_call_id="member-tc-1",
            ),
            Message(role="assistant", content="SQL agent final answer"),
        ],
    )


def _assistant_segments(messages: list[ChatMessage]) -> list[ChatMessageSegment]:
    assistant = [m for m in messages if m.type == ChatMessageType.ASSISTANT]
    assert len(assistant) == 1
    return assistant[0].segments


def _root(segment: ChatMessageSegment) -> Any:
    return segment.root


def _delegating_message() -> ChatMessage:
    return ChatMessage(
        id="assistant-1",
        type=ChatMessageType.ASSISTANT,
        status=ChatMessageStatus.COMPLETED,
        segments=[
            ChatMessageSegment(ChatTextSegment(segment_type="text", content="Delegating")),
            ChatMessageSegment(
                ChatToolCallSegment(
                    segment_type="tool_call",
                    tool_call_id="tc-1",
                    tool_name="delegate_task_to_member",
                    tool_args={"member_id": "member-sql", "task": "query"},
                    status=ToolCallStatus.COMPLETED,
                )
            ),
        ],
    )


def test_member_run_trace_builds_nested_segments_under_parent_call() -> None:
    trace = sub_agent_trace_from_member_run(_member_run(), session_id="session-1", parent_id="tc-1")

    assert trace.agent_name == "SQL Agent"
    assert trace.usage is not None
    assert trace.usage.input_tokens == 680
    assert trace.usage.output_tokens == 70
    nested_tool_calls = [
        _root(segment)
        for segment in trace.segments
        if isinstance(_root(segment), ChatToolCallSegment)
    ]
    assert [call.tool_call_id for call in nested_tool_calls] == ["member-tc-1"]
    assert nested_tool_calls[0].parent_id == "tc-1"
    nested_text = [
        _root(segment).content
        for segment in trace.segments
        if isinstance(_root(segment), ChatTextSegment)
    ]
    assert nested_text == ["SQL agent final answer"]


def test_trace_record_round_trips_through_the_session_blob() -> None:
    trace = sub_agent_trace_from_member_run(_member_run(), session_id="session-1", parent_id="tc-1")

    record = json.loads(
        json.dumps(serialize_sub_agent_trace(trace, member_session_id="member-session"))
    )
    rehydrated = sub_agent_trace_from_record(record)

    assert rehydrated.agent_name == "SQL Agent"
    assert rehydrated.usage is not None
    assert (rehydrated.usage.input_tokens, rehydrated.usage.output_tokens) == (680, 70)
    assert len(rehydrated.segments) == len(trace.segments)
    assert _root(rehydrated.segments[0]).parent_id == "tc-1"


def test_apply_sub_agent_traces_attaches_usage_and_nested_segments() -> None:
    message = _delegating_message()
    trace = sub_agent_trace_from_member_run(_member_run(), session_id="session-1", parent_id="tc-1")

    enriched = apply_sub_agent_traces([message], {"tc-1": trace})

    segments = _assistant_segments(enriched)
    delegation = _root(segments[1])
    assert isinstance(delegation, ChatToolCallSegment)
    assert delegation.usage is not None
    assert (delegation.usage.input_tokens, delegation.usage.output_tokens) == (680, 70)
    assert delegation.agent_name == "SQL Agent"
    nested = [segment for segment in segments[2:] if _root(segment).parent_id == "tc-1"]
    assert nested, segments
    assert any(
        isinstance(_root(segment), ChatTextSegment)
        and _root(segment).content == "SQL agent final answer"
        for segment in nested
    )


def test_apply_sub_agent_traces_does_not_duplicate_nested_segments() -> None:
    message = _delegating_message()
    trace = SubAgentTrace(
        agent_name="SQL Agent",
        usage=RunTokenUsage(input_tokens=680, output_tokens=70, total_tokens=750),
        segments=(
            ChatMessageSegment(
                ChatTextSegment(
                    segment_type="text", content="SQL agent final answer", parent_id="tc-1"
                )
            ),
        ),
    )

    enriched = apply_sub_agent_traces([message], {"tc-1": trace})

    assert apply_sub_agent_traces(enriched, {"tc-1": trace}) == enriched


def test_agno_messages_convert_delegation_call_into_wire_segments() -> None:
    messages = agno_messages_to_chat_messages(
        [
            Message(role="user", content="make a chart"),
            Message(
                role="assistant",
                content="Delegating",
                tool_calls=[
                    _tool_call(
                        "tc-1",
                        "delegate_task_to_member",
                        {"member_id": "member-sql", "task": "query"},
                    )
                ],
            ),
            Message(role="tool", content="SQL agent final answer", tool_call_id="tc-1"),
            Message(role="assistant", content="All done"),
        ],
        session_id="session-1",
    )

    assert len(messages) == 2
    segments = _assistant_segments(messages)
    delegation = next(
        _root(segment)
        for segment in segments
        if isinstance(_root(segment), ChatToolCallSegment) and _root(segment).tool_call_id == "tc-1"
    )
    assert is_delegation_tool_name(delegation.tool_name)
