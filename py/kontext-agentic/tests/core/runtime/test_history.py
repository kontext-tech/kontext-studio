"""Unit tests for runtime history assembly, snapshots, and traces."""

from __future__ import annotations

import json

from kontext.agentic.core.runtime.history import (
    build_model_messages,
    build_snapshot_messages,
    build_trace_record,
)
from kontext.agentic.core.runtime.state import StateMessage, state_message_from_parts
from kontext.agentic.core.tools import ToolRegistry, ToolResultParser
from kontext.common.contracts import (
    AgentConfig,
    CompactionSettings,
    TextPart,
    ToolCallPart,
    ToolResultPart,
)
from kontext.schema import (
    ChatMessageSegment,
    ChatMessageType,
    ChatTextSegment,
    ChatToolCallSegment,
    DiscoveryResult,
    RunTokenUsage,
    ToolCallStatus,
)


def _user(text: str) -> StateMessage:
    return state_message_from_parts("user", (TextPart(text=text),))


def _assistant(text: str) -> StateMessage:
    return state_message_from_parts("assistant", (TextPart(text=text),))


def _assistant_tools(*calls: tuple[str, str]) -> StateMessage:
    return state_message_from_parts(
        "assistant",
        tuple(
            ToolCallPart(tool_call_id=call_id, tool_name=name, arguments={"query": "x"})
            for call_id, name in calls
        ),
    )


def _tool_result(call_id: str, name: str, content: str) -> StateMessage:
    return state_message_from_parts(
        "tool",
        (ToolResultPart(tool_call_id=call_id, tool_name=name, content=content),),
    )


def _texts(messages: tuple) -> list[str]:
    texts: list[str] = []
    for message in messages:
        for part in message.parts:
            if isinstance(part, TextPart):
                texts.append(part.text)
    return texts


def test_history_window_limits_runs_and_keeps_current_turn() -> None:
    messages = [
        _user("u1"),
        _assistant("a1"),
        _user("u2"),
        _assistant("a2"),
        _user("u3"),
    ]

    selected = build_model_messages(
        messages,
        config=AgentConfig(summary=False, num_history_runs=1),
    )
    assert _texts(selected) == ["u2", "a2", "u3"]

    no_history = build_model_messages(
        messages,
        config=AgentConfig(summary=False, add_history_to_context=False),
    )
    assert _texts(no_history) == ["u3"]


def test_history_compaction_summary_replaces_folded_prefix() -> None:
    messages = [_user("u1"), _assistant("a1"), _user("u2"), _assistant("a2"), _user("u3")]

    selected = build_model_messages(
        messages,
        config=AgentConfig(summary=False, num_history_runs=5),
        compaction={"folded_message_count": 2, "summary": "earlier turns"},
    )

    assert isinstance(selected[0].parts[0], TextPart)
    assert "earlier turns" in selected[0].parts[0].text
    assert _texts(selected[1:]) == ["u2", "a2", "u3"]


def test_model_messages_sanitize_tool_results_for_model_only() -> None:
    image_payload = "A" * 4000
    raw = json.dumps(
        {
            "type": "python_execution",
            "success": True,
            "message": "ok",
            "outputs": [{"type": "image", "mimeType": "image/png", "content": image_payload}],
            "actions": [{"actionType": "upsertBlock", "payload": {"data": "ui-only"}}],
        }
    )
    messages = [
        _user("run"),
        _assistant_tools(("c1", "execute_python_code")),
        _tool_result("c1", "execute_python_code", raw),
    ]

    selected = build_model_messages(messages, config=AgentConfig(summary=False))

    assert len(selected) == 3
    result_part = next(part for part in selected[2].parts if isinstance(part, ToolResultPart))
    assert isinstance(result_part, ToolResultPart)
    parsed = json.loads(result_part.content)
    assert "actions" not in parsed
    assert parsed["outputs"][0]["omitted"] is True
    assert image_payload not in result_part.content
    # The stored conversation snapshot keeps the original payload.
    stored_part = messages[2].message.parts[0]
    assert isinstance(stored_part, ToolResultPart)
    assert stored_part.content == raw


def test_model_messages_truncate_oversized_tool_results() -> None:
    large = json.dumps({"type": "text", "content": "x" * 30000})
    messages = [
        _user("read"),
        _assistant_tools(("c1", "get_notebook")),
        _tool_result("c1", "get_notebook", large),
    ]

    selected = build_model_messages(messages, config=AgentConfig(summary=False))

    result_part = selected[2].parts[0]
    assert isinstance(result_part, ToolResultPart)
    assert "tool result truncated" in result_part.content
    assert len(result_part.content) < len(large)


def test_history_tool_call_budget_trims_old_tool_calls_and_results() -> None:
    messages = [
        _user("u1"),
        _assistant_tools(("c1", "search"), ("c2", "search")),
        _tool_result("c1", "search", '{"success": true, "message": "one"}'),
        _tool_result("c2", "search", '{"success": true, "message": "two"}'),
        _assistant("a1"),
        _user("u2"),
    ]

    selected = build_model_messages(
        messages,
        config=AgentConfig(summary=False, num_history_runs=1, max_tool_calls_from_history=1),
    )

    tool_call_ids = [
        part.tool_call_id
        for message in selected
        for part in message.parts
        if isinstance(part, ToolCallPart)
    ]
    result_ids = [
        part.tool_call_id
        for message in selected
        for part in message.parts
        if isinstance(part, ToolResultPart)
    ]
    assert tool_call_ids == ["c2"]
    assert result_ids == ["c2"]


def test_mid_turn_compaction_replaces_older_steps_but_keeps_user_request() -> None:
    messages = [
        _user("build a notebook"),
        _assistant_tools(("c1", "add_python")),
        _tool_result("c1", "add_python", '{"success":true}'),
        _assistant_tools(("c2", "execute_python_code")),
        _tool_result("c2", "execute_python_code", '{"success":true}'),
        _assistant("done"),
    ]

    selected = build_model_messages(
        messages,
        config=AgentConfig(summary=False, num_history_runs=5),
        compaction={"folded_message_count": 3, "summary": "added first block"},
    )

    # User request stays first, summary follows, then the retained step.
    assert _texts(selected[:2]) == [
        "build a notebook",
        "Summary of earlier conversation:\nadded first block",
    ]
    tool_call_ids = [
        part.tool_call_id
        for message in selected
        for part in message.parts
        if isinstance(part, ToolCallPart)
    ]
    assert tool_call_ids == ["c2"]
    assert _texts(selected[-1:]) == ["done"]


def test_rolling_summary_replaces_covered_history() -> None:
    messages = [_user("u1"), _assistant("a1"), _user("u2"), _assistant("a2"), _user("u3")]

    selected = build_model_messages(
        messages,
        config=AgentConfig(summary=True, compaction=CompactionSettings(enabled=False)),
        rolling_summary={"covered_message_count": 2, "summary": "rolled summary"},
    )

    assert "rolled summary" in selected[0].parts[0].text  # type: ignore[union-attr]
    assert _texts(selected[1:]) == ["u2", "a2", "u3"]


def test_snapshot_merges_assistant_messages_and_embeds_delegation_trace() -> None:
    usage = RunTokenUsage(input_tokens=12, output_tokens=3, total_tokens=15)
    nested_segment = ChatMessageSegment(
        ChatTextSegment(segment_type="text", content="member output", parent_id="d1")
    )
    messages = [
        _user("delegate please"),
        state_message_from_parts(
            "assistant",
            (
                TextPart(text="Delegating"),
                ToolCallPart(
                    tool_call_id="d1",
                    tool_name="delegate_task_to_member",
                    arguments={"member_id": "agent-1-member-1", "task": "look it up"},
                ),
            ),
        ),
        _tool_result("d1", "delegate_task_to_member", "member output"),
        _assistant("All done"),
    ]
    traces = {
        "d1": {
            "agent_name": "member-1",
            "agent_id": "agent-1-member-1",
            "usage": usage.model_dump(mode="json", exclude_none=True),
            "segments": [nested_segment.model_dump(mode="json", exclude_none=True)],
        }
    }

    snapshot = build_snapshot_messages(
        state_messages=messages,
        traces=traces,
        system_instructions="system prompt",
        tool_parser=ToolResultParser(),
        session_id="snapshot-session",
    )

    assert snapshot[0].type == ChatMessageType.SYSTEM
    assert snapshot[1].type == ChatMessageType.USER
    assistant_messages = [m for m in snapshot if m.type == ChatMessageType.ASSISTANT]
    assert len(assistant_messages) == 1
    segments = assistant_messages[0].segments
    delegation = next(
        segment.root
        for segment in segments
        if isinstance(segment.root, ChatToolCallSegment) and segment.root.tool_call_id == "d1"
    )
    assert delegation.status is ToolCallStatus.COMPLETED
    assert delegation.agent_name == "member-1"
    assert delegation.usage is not None
    assert (delegation.usage.input_tokens, delegation.usage.output_tokens) == (12, 3)
    assert any(
        isinstance(segment.root, ChatTextSegment)
        and segment.root.content == "member output"
        and segment.root.parent_id == "d1"
        for segment in segments
    )
    assert any(
        isinstance(segment.root, ChatTextSegment) and segment.root.content == "All done"
        for segment in segments
    )


def test_trace_record_round_trips_with_nested_segments_and_usage() -> None:
    member_messages = [
        _user("member task"),
        state_message_from_parts(
            "assistant",
            (
                ToolCallPart(
                    tool_call_id="member-tc-1",
                    tool_name="conf_member_lookup",
                    arguments={"query": "sales"},
                ),
            ),
        ),
        _tool_result(
            "member-tc-1", "conf_member_lookup", '{"success": true, "tool": "conf_member_lookup"}'
        ),
        _assistant("SQL agent final answer"),
    ]
    usage = RunTokenUsage(input_tokens=680, output_tokens=70, total_tokens=750)

    record = build_trace_record(
        agent_name="SQL Agent",
        agent_id="member-sql",
        usage=usage,
        messages=member_messages,
        tool_parser=ToolResultParser(),
        parent_id="tc-1",
        session_id="session-1",
    )

    serialized = json.loads(json.dumps(record))
    assert serialized["agent_name"] == "SQL Agent"
    assert serialized["usage"]["input_tokens"] == 680
    segments = [ChatMessageSegment.model_validate(segment) for segment in serialized["segments"]]
    nested_tool_calls = [
        segment.root for segment in segments if isinstance(segment.root, ChatToolCallSegment)
    ]
    assert [call.tool_call_id for call in nested_tool_calls] == ["member-tc-1"]
    assert nested_tool_calls[0].parent_id == "tc-1"
    nested_text = [
        segment.root.content for segment in segments if isinstance(segment.root, ChatTextSegment)
    ]
    assert nested_text == ["SQL agent final answer"]


def test_snapshot_parses_registered_tool_results_into_typed_models() -> None:
    registry = ToolRegistry()
    registry.register_tool(name="typed_discovery", result_class=DiscoveryResult)
    parser = ToolResultParser(registry=registry)
    payload = json.dumps(
        {"success": True, "message": "found", "query": "active customers", "type": "discovery"}
    )
    messages = [
        _user("how many active customers?"),
        _assistant_tools(("c1", "typed_discovery")),
        _tool_result("c1", "typed_discovery", payload),
    ]

    snapshot = build_snapshot_messages(
        state_messages=messages,
        traces={},
        system_instructions=None,
        tool_parser=parser,
        session_id="typed-snapshot",
    )

    tool_segment = next(
        segment.root
        for message in snapshot
        for segment in message.segments
        if isinstance(segment.root, ChatToolCallSegment)
    )
    assert tool_segment.result is not None
    assert isinstance(tool_segment.result.root, DiscoveryResult)
    assert tool_segment.result.root.query == "active customers"


def test_history_trimming_tool_calls_drops_stale_provider_state() -> None:
    from kontext.common.contracts import ModelMessage

    messages = [
        StateMessage(
            id="m1",
            message=ModelMessage(
                role="assistant",
                parts=(
                    TextPart(text="Checking..."),
                    ToolCallPart(tool_call_id="c1", tool_name="search", arguments={}),
                ),
                provider_state={"content": [{"type": "tool_use", "id": "c1"}]},
            ),
        ),
        _tool_result("c1", "search", '{"success": true}'),
        _user("u2"),
    ]

    retained = build_model_messages(
        messages,
        config=AgentConfig(summary=False, num_history_runs=1),
    )
    assert retained[0].provider_state == {"content": [{"type": "tool_use", "id": "c1"}]}

    trimmed = build_model_messages(
        messages,
        config=AgentConfig(summary=False, num_history_runs=1, max_tool_calls_from_history=0),
    )
    assert trimmed[0].role == "assistant"
    assert trimmed[0].provider_state is None
    assert [part.text for part in trimmed[0].parts if isinstance(part, TextPart)] == ["Checking..."]
    assert all(not isinstance(part, ToolCallPart) for part in trimmed[0].parts)
