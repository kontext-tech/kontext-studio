"""Persisted delegated-member traces in neutral chat-message history."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from agno.metrics import RunMetrics
from agno.models.message import Message
from agno.run.agent import RunOutput
from agno.run.team import TeamRunOutput
from agno.session.team import TeamSession

from kontext.harness.agno.history import (
    SubAgentTrace,
    agno_messages_to_chat_messages,
    apply_sub_agent_traces,
    legacy_team_member_traces_from_session,
    sub_agent_traces_from_harness_state,
)
from kontext.schema import (
    ChatMessage,
    ChatMessageSegment,
    ChatMessageStatus,
    ChatMessageType,
    ChatTextSegment,
    ChatToolCallSegment,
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
        parent_run_id="team-run-1",
        agent_id="team-sql",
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


def _team_session() -> SimpleNamespace:
    member_run = _member_run()
    team_run = SimpleNamespace(
        run_id="team-run-1",
        parent_run_id=None,
        messages=[
            Message(role="user", content="make a chart"),
            Message(
                role="assistant",
                content="Delegating",
                tool_calls=[
                    _tool_call(
                        "tc-1",
                        "delegate_task_to_member",
                        {"member_id": "team-sql", "task": "query"},
                    )
                ],
            ),
            Message(role="tool", content="SQL agent final answer", tool_call_id="tc-1"),
            Message(role="assistant", content="All done"),
        ],
        member_responses=[member_run],
    )
    return SimpleNamespace(runs=[member_run, team_run])


def _assistant_segments(messages: list[ChatMessage]) -> list[ChatMessageSegment]:
    assistant = [m for m in messages if m.type == ChatMessageType.ASSISTANT]
    assert len(assistant) == 1
    return assistant[0].segments


def _root(segment: ChatMessageSegment) -> Any:
    return segment.root


def test_team_member_traces_map_delegation_calls_to_member_runs() -> None:
    traces = legacy_team_member_traces_from_session(_team_session(), session_id="session-1")

    assert set(traces) == {"tc-1"}
    trace = traces["tc-1"]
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


def test_history_application_embeds_member_trace_under_delegation_call() -> None:
    session = _team_session()
    traces = legacy_team_member_traces_from_session(session, session_id="session-1")
    team_run = session.runs[1]

    messages = agno_messages_to_chat_messages(
        team_run.messages,
        session_id="session-1",
    )
    messages = apply_sub_agent_traces(messages, traces)

    segments = _assistant_segments(messages)
    delegation = next(
        _root(segment)
        for segment in segments
        if isinstance(_root(segment), ChatToolCallSegment) and _root(segment).tool_call_id == "tc-1"
    )
    assert delegation.usage is not None
    assert delegation.usage.input_tokens == 680
    assert delegation.usage.output_tokens == 70
    assert delegation.agent_name == "SQL Agent"
    assert any(
        isinstance(_root(segment), ChatToolCallSegment)
        and _root(segment).parent_id == "tc-1"
        and _root(segment).tool_call_id == "member-tc-1"
        for segment in segments
    )


def test_apply_sub_agent_traces_enriches_old_snapshots_once() -> None:
    message = ChatMessage(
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
                    tool_args={"member_id": "team-sql"},
                    status=ToolCallStatus.COMPLETED,
                )
            ),
        ],
    )
    trace = SubAgentTrace(
        agent_name="SQL Agent",
        usage=_member_usage(),
        segments=(
            ChatMessageSegment(
                ChatTextSegment(
                    segment_type="text", content="SQL agent final answer", parent_id="tc-1"
                )
            ),
        ),
    )

    enriched = apply_sub_agent_traces([message], {"tc-1": trace})

    delegation = _root(enriched[0].segments[1])
    assert isinstance(delegation, ChatToolCallSegment)
    assert delegation.usage is not None
    assert delegation.usage.input_tokens == 680
    assert delegation.agent_name == "SQL Agent"
    assert len(enriched[0].segments) == 3
    assert _root(enriched[0].segments[2]).parent_id == "tc-1"

    assert apply_sub_agent_traces(enriched, {"tc-1": trace}) == enriched


def _member_usage():
    from kontext.schema import RunTokenUsage

    return RunTokenUsage(input_tokens=680, output_tokens=70, total_tokens=750)


def test_sub_agent_traces_from_harness_state_reads_persisted_team_session() -> None:
    member_run = RunOutput(
        run_id="member-run-1",
        agent_id="team-sql",
        agent_name="SQL Agent",
        parent_run_id="team-run-1",
        messages=_member_run().messages,
        metrics=RunMetrics(input_tokens=680, output_tokens=70, total_tokens=750),
    )
    team_run = TeamRunOutput(
        run_id="team-run-1",
        team_id="team-1",
        team_name="Data Team",
        messages=_team_session().runs[1].messages,
        metrics=RunMetrics(input_tokens=1200, output_tokens=80, total_tokens=1280),
        member_responses=[member_run],
    )
    session = TeamSession(
        session_id="session-1",
        team_id="team-1",
        runs=[member_run, team_run],
    )

    blob = json.dumps(session.to_dict())
    traces = sub_agent_traces_from_harness_state(blob, session_id="session-1")

    assert traces is not None
    assert set(traces) == {"tc-1"}
    assert traces["tc-1"].agent_name == "SQL Agent"
    assert traces["tc-1"].usage is not None
    assert traces["tc-1"].usage.input_tokens == 680


def test_sub_agent_traces_from_harness_state_ignores_non_team_or_invalid_state() -> None:
    assert sub_agent_traces_from_harness_state(None) is None
    assert sub_agent_traces_from_harness_state("not json") is None
    assert (
        sub_agent_traces_from_harness_state(
            json.dumps({"session_type": "agent", "runs": [{"run_id": "run-1"}]})
        )
        is None
    )
