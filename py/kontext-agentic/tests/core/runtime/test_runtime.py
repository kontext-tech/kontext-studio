"""Focused behavior tests for the in-repo agent runtime."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import pytest

from kontext.agentic.core import StreamOptions
from kontext.agentic.core.runtime import AgentRuntime
from kontext.agentic.core.runtime.compaction import (
    SUMMARY_SYSTEM_PROMPT,
    build_summary_request,
    compaction_threshold,
    plan_compaction,
)
from kontext.agentic.core.runtime.state import RuntimeState, StateMessage, serialize_messages
from kontext.agentic.core.shared_session_store import SharedSessionStore
from kontext.agentic.core.tools import tool_meta
from kontext.common.contracts import (
    AgentConfig,
    CompactionSettings,
    ModelUsage,
    TextPart,
)
from kontext.common.jobs.trigger_actor import agent_actor
from kontext.common.protocols import InMemorySessionPersistence
from kontext.schema import (
    ArtifactOrigin,
    ArtifactProvenance,
    ArtifactType,
    ChatMessage,
    ChatMessageType,
    PythonExecutionResult,
    PythonSavedTable,
    RunCompletedEventData,
    RunEvent,
    RunStartedEventData,
    RunUsageEventData,
    SimpleRunEvent,
    ToolCall,
    ToolCallCompletedEventData,
    ToolCallResult,
    ToolCallStartedEventData,
)

from .harness import build_runtime
from .scenarios import (
    ModelStep,
    Scenario,
    ScenarioTool,
    collect_events,
    completed_tool_calls,
    event_types,
    make_scenario_tool,
    paused_tool_calls,
)
from .scripted_model import ScriptedModelClient


def _leaf_scenario(
    script: tuple[ModelStep, ...],
    *,
    session_id: str = "runtime-session",
    tools: tuple[Any, ...] = (),
) -> Scenario:
    return Scenario(name="runtime-test", session_id=session_id, script=script, tools=tools)


async def _events(
    runtime: AgentRuntime,
    scenario: Scenario,
    *,
    message: str | None = None,
    tool_outputs: Any = None,
) -> list[SimpleRunEvent]:
    return [
        event
        async for event in runtime.stream_response(
            scenario.message if message is None else message,
            session_id=scenario.session_id,
            user_id=scenario.user_id,
            options=StreamOptions(tool_outputs=tool_outputs),
        )
    ]


@pytest.fixture(autouse=True)
def _full_tool_call_visibility(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROJECT_AGENT_TOOL_CALL_CLIENT_POLICY", "full")


async def test_run_started_and_completed_metadata_with_usage() -> None:
    store = InMemorySessionPersistence()
    scenario = _leaf_scenario(
        (
            ModelStep(
                final_text="Hi",
                reasoning="plan",
                usage=ModelUsage(
                    input_tokens=12,
                    output_tokens=3,
                    total_tokens=15,
                    cache_read_tokens=2,
                    reasoning_tokens=1,
                ),
            ),
        ),
        session_id="meta-session",
    )
    runtime = build_runtime(scenario, store=store)

    events = await collect_events(runtime, scenario)

    started = events[0]
    assert started.event_type is RunEvent.RUNSTARTED
    assert started.content == "Agent started processing"
    assert started.event_data is not None
    started_data = started.event_data.root
    assert isinstance(started_data, RunStartedEventData)
    assert (started_data.model, started_data.canonical_model_id, started_data.adapter_type) == (
        "model",
        "scripted/model",
        "scripted",
    )
    assert (started_data.connection_kind, started_data.session_id) == (
        "scripted",
        "meta-session",
    )
    assert started_data.model_selection_id is None

    completed = events[-1]
    assert completed.event_type is RunEvent.RUNCOMPLETED
    assert completed.content == "Hi"
    assert completed.done is True
    assert completed.event_data is not None
    completed_data = completed.event_data.root
    assert isinstance(completed_data, RunCompletedEventData)
    assert completed_data.usage is not None
    usage = completed_data.usage
    assert (usage.input_tokens, usage.output_tokens, usage.total_tokens) == (12, 3, 15)
    assert (usage.cache_read_tokens, usage.reasoning_tokens) == (2, 1)
    assert usage.context_tokens == 15
    assert completed_data.parent_run_id is None

    usage_events = [
        event.event_data.root
        for event in events
        if event.event_type is RunEvent.RUNUSAGE and event.event_data is not None
    ]
    assert len(usage_events) == 1
    assert isinstance(usage_events[0], RunUsageEventData)
    assert usage_events[0].usage is not None
    assert usage_events[0].usage.input_tokens == 12
    assert any(event.reasoning == "plan" for event in events)

    records = await store.list_messages("meta-session")
    messages = [ChatMessage.model_validate_json(record.message_json) for record in records]
    assert messages[0].type == ChatMessageType.SYSTEM
    assert messages[-1].type == ChatMessageType.ASSISTANT
    assert "Hi" in records[-1].message_json


async def test_reasoning_is_suppressed_when_client_policy_is_safe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PROJECT_AGENT_TOOL_CALL_CLIENT_POLICY", "safe")
    scenario = _leaf_scenario((ModelStep(final_text="answer", reasoning="private thinking"),))

    events = await collect_events(build_runtime(scenario), scenario)

    assert all(event.reasoning is None for event in events)


async def test_missing_usage_is_omitted_from_completed_event() -> None:
    scenario = _leaf_scenario((ModelStep(final_text="ok"),))

    events = await collect_events(build_runtime(scenario), scenario)

    completed = events[-1]
    assert completed.event_type is RunEvent.RUNCOMPLETED
    assert completed.event_data is not None
    assert isinstance(completed.event_data.root, RunCompletedEventData)
    assert completed.event_data.root.usage is None
    assert not [event for event in events if event.event_type is RunEvent.RUNUSAGE]


async def test_provider_failure_emits_run_error_and_persists_snapshot() -> None:
    store = InMemorySessionPersistence()
    scenario = _leaf_scenario(
        (ModelStep(fail_kind="authentication", fail_message="invalid api key"),),
        session_id="error-session",
    )
    runtime = build_runtime(scenario, store=store)

    events = await collect_events(runtime, scenario)

    error_events = [event for event in events if event.event_type is RunEvent.RUNERROR]
    assert len(error_events) == 1
    assert error_events[0].error_details == "invalid api key"
    assert error_events[0].done is True
    records = await store.list_messages("error-session")
    assert records and ChatMessage.model_validate_json(records[-1].message_json).type == (
        ChatMessageType.USER
    )


async def test_stale_tool_outputs_without_pause_return_error() -> None:
    scenario = _leaf_scenario((ModelStep.done(),), session_id="stale-session")
    runtime = build_runtime(scenario)
    output = ToolCall(tool_call_id="call-1", tool_name="conf_x", result=ToolCallResult(root="ok"))

    events = [
        event
        async for event in runtime.stream_response(
            "hi",
            session_id="stale-session",
            options=StreamOptions(tool_outputs=[output]),
        )
    ]

    assert len(events) == 1
    assert events[0].event_type is RunEvent.RUNERROR
    assert events[0].error_details is not None
    assert "resend your message" in events[0].error_details


async def test_legacy_agno_blob_is_ignored_and_replaced() -> None:
    store = InMemorySessionPersistence()
    store.runtime_states["legacy-session"] = json.dumps(
        {"runs": [{"run_id": "r1", "status": "paused", "messages": []}]}
    )
    scenario = _leaf_scenario((ModelStep.done("fresh"),), session_id="legacy-session")
    runtime = build_runtime(scenario, store=store)

    stale_events = [
        event
        async for event in runtime.stream_response(
            "hi",
            session_id="legacy-session",
            options=StreamOptions(
                tool_outputs=[
                    ToolCall(
                        tool_call_id="call-1",
                        tool_name="conf_x",
                        result=ToolCallResult(root="ok"),
                    )
                ]
            ),
        )
    ]
    assert stale_events[0].event_type is RunEvent.RUNERROR
    assert stale_events[0].error_details is not None
    assert "resend your message" in stale_events[0].error_details

    fresh_events = await collect_events(runtime, scenario)
    assert fresh_events[-1].event_type is RunEvent.RUNCOMPLETED
    stored = json.loads(await store.load_runtime_state("legacy-session") or "{}")
    assert stored["schema_version"] == 1


async def test_overflow_recovery_compacts_and_retries_once() -> None:
    store = InMemorySessionPersistence()
    config = AgentConfig(
        summary=False,
        compaction=CompactionSettings(
            enabled=True, trigger_ratio=0.99, retain_turns=1, recover_on_overflow=True
        ),
    )
    scenario = _leaf_scenario((ModelStep.done("placeholder"),), session_id="overflow-session")
    client = ScriptedModelClient(
        {
            scenario.instruction: [
                ModelStep.done("one"),
                ModelStep.done("two"),
                ModelStep(fail_kind="context_overflow", fail_message="maximum context length"),
                ModelStep.done("three"),
            ]
        },
        summary_text="Compacted earlier turns.",
    )
    runtime = build_runtime(scenario, store=store, config=config, client=client)

    first = [
        event async for event in runtime.stream_response("first", session_id="overflow-session")
    ]
    second = [
        event async for event in runtime.stream_response("second", session_id="overflow-session")
    ]
    third = [
        event async for event in runtime.stream_response("third", session_id="overflow-session")
    ]

    assert first[-1].event_type is RunEvent.RUNCOMPLETED
    assert second[-1].event_type is RunEvent.RUNCOMPLETED
    assert third[-1].event_type is RunEvent.RUNCOMPLETED
    assert third[-1].content == "three"
    assert RunEvent.RUNERROR not in event_types(third)
    assert len(client.summary_requests) == 1
    assert client.summary_requests[0].system == SUMMARY_SYSTEM_PROMPT

    state_json = await store.load_runtime_state("overflow-session")
    assert state_json is not None
    state = json.loads(state_json)
    assert state["compaction"]["folded_message_count"] == 2
    assert state["compaction"]["summary"] == "Compacted earlier turns."


async def test_bind_current_execution_run_id_sets_and_clears_session_state() -> None:
    store = InMemorySessionPersistence()
    scenario = _leaf_scenario((ModelStep.done("placeholder"),), session_id="bind-session")
    client = ScriptedModelClient(
        {scenario.instruction: [ModelStep.done("first"), ModelStep.done("second")]}
    )
    runtime = build_runtime(scenario, store=store, client=client)

    runtime.bind_current_execution_run_id("run-123")
    events = [event async for event in runtime.stream_response("hi", session_id="bind-session")]
    assert events[-1].event_type is RunEvent.RUNCOMPLETED
    state = json.loads(await store.load_runtime_state("bind-session") or "{}")
    assert state["session_state"]["kontext"]["current_execution_run_id"] == "run-123"

    runtime.bind_current_execution_run_id(None)
    events = [event async for event in runtime.stream_response("again", session_id="bind-session")]
    assert events[-1].event_type is RunEvent.RUNCOMPLETED
    state = json.loads(await store.load_runtime_state("bind-session") or "{}")
    assert "current_execution_run_id" not in state["session_state"]["kontext"]


async def test_resume_registers_saved_tables_in_shared_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    scenario = Scenario(
        name="saved-table-resume",
        session_id="saved-table-session",
        tools=(make_scenario_tool(recorded, "conf_execute_python_code", external_execution=True),),
        script=(
            ModelStep.call("conf_execute_python_code", notebook_id="nb-1"),
            ModelStep.done(),
        ),
        recorded_calls=recorded,
    )
    link_calls: list[dict[str, Any]] = []

    async def fake_link(**kwargs: Any) -> bool:
        link_calls.append(kwargs)
        return True

    monkeypatch.setattr(
        "kontext.agentic.core.runtime.tool_execution.link_artifact_to_session",
        fake_link,
    )
    runtime = build_runtime(scenario, store=store)
    pause_events = await collect_events(runtime, scenario)
    paused = paused_tool_calls(pause_events)
    assert paused and paused[0].tool_call_id

    data_table_id = str(uuid4())
    provenance = ArtifactProvenance(
        origin=ArtifactOrigin.AGENTPYTHON, created_by=agent_actor("python_tool")
    )
    output = ToolCall(
        tool_call_id=paused[0].tool_call_id,
        tool_name="conf_execute_python_code",
        result=ToolCallResult(
            root=PythonExecutionResult(
                success=True,
                message="ok",
                saved_tables=[
                    PythonSavedTable(data_table_id=data_table_id, title="Saved", row_count=3)
                ],
                provenance=provenance,
            )
        ),
    )
    resumed = await collect_events(runtime, scenario, tool_outputs=[output])
    assert RunEvent.RUNCOMPLETED in event_types(resumed)
    assert RunEvent.RUNERROR not in event_types(resumed)

    state = json.loads(await store.load_runtime_state("saved-table-session") or "{}")
    shared = SharedSessionStore(state["session_state"])
    descriptor = shared.get_artifact_descriptor(data_table_id)
    assert descriptor is not None
    assert descriptor.title == "Saved"
    assert descriptor.row_count == 3
    assert link_calls
    assert link_calls[0]["artifact_id"] == data_table_id
    assert link_calls[0]["artifact_type"] == ArtifactType.DATATABLE
    assert link_calls[0]["provenance"] is provenance


async def test_safe_policy_hides_non_visible_tool_events_and_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PROJECT_AGENT_TOOL_CALL_CLIENT_POLICY", "safe")
    recorded: list[str] = []
    hidden = make_scenario_tool(recorded, "conf_hidden")

    def visible(query: str) -> str:
        recorded.append("conf_visible")
        return json.dumps({"success": True, "message": "ok", "tool": "conf_visible"})

    visible_callable = tool_meta(
        name="conf_visible",
        display_name="conf_visible",
        description="visible",
        emit_tool_call=True,
    )(visible)
    scenario = _leaf_scenario(
        (
            ModelStep.call("conf_hidden", query="a"),
            ModelStep.call("conf_visible", query="b"),
            ModelStep.done("done"),
        ),
        tools=(hidden, ScenarioTool(name="conf_visible", callable=visible_callable)),
    )

    events = await collect_events(build_runtime(scenario), scenario)

    assert recorded == ["conf_hidden", "conf_visible"]
    tool_events = [
        event
        for event in events
        if event.event_type in (RunEvent.TOOLCALLSTARTED, RunEvent.TOOLCALLCOMPLETED)
    ]
    wire_tools = []
    for event in tool_events:
        assert event.event_data is not None
        root = event.event_data.root
        assert isinstance(root, (ToolCallStartedEventData, ToolCallCompletedEventData))
        if root.tool is not None:
            wire_tools.append(root.tool)
    assert wire_tools and all(tool.tool_name == "conf_visible" for tool in wire_tools)
    assert all(tool.tool_args is None for tool in wire_tools)
    assert all(tool.result is None for tool in wire_tools)
    completed = completed_tool_calls(events)
    assert [tool.tool_name for tool in completed] == ["conf_visible"]
    assert events[0].event_data is not None
    assert isinstance(events[0].event_data.root, RunStartedEventData)
    assert tool_events[0].event_data is not None
    assert isinstance(tool_events[0].event_data.root, ToolCallStartedEventData)
    assert tool_events[-1].event_data is not None
    assert isinstance(tool_events[-1].event_data.root, ToolCallCompletedEventData)


def test_compaction_helpers() -> None:
    assert compaction_threshold(context_window=None, trigger_ratio=0.8) is None
    assert compaction_threshold(context_window=1000, trigger_ratio=0.8) == 800

    from kontext.agentic.core.runtime.state import state_message_from_parts

    def user(text: str) -> StateMessage:
        return state_message_from_parts("user", (TextPart(text=text),))

    def assistant(text: str) -> StateMessage:
        return state_message_from_parts("assistant", (TextPart(text=text),))

    messages = [user("u1"), assistant("a1"), user("u2"), assistant("a2"), user("u3")]
    plan = plan_compaction(messages, retain_turns=1)
    assert plan is not None
    assert plan.fold_until == 2
    assert [message.message.parts[0] for message in plan.messages_to_fold] == [
        TextPart(text="u1"),
        TextPart(text="a1"),
    ]
    assert plan_compaction(messages, retain_turns=1, already_folded=2) is None

    zero_retain = plan_compaction(messages, retain_turns=0)
    assert zero_retain is not None and zero_retain.fold_until == 4

    request = build_summary_request(plan.messages_to_fold, existing_summary="prev summary")
    assert request.system == SUMMARY_SYSTEM_PROMPT
    assert len(request.messages) == 1
    part = request.messages[0].parts[0]
    assert isinstance(part, TextPart)
    text = part.text
    assert "prev summary" in text
    assert "User: u1" in text and "Assistant: a1" in text


def test_state_round_trip_and_usage_snapshot() -> None:
    from kontext.agentic.core.runtime.state import UsageSnapshot, state_message_from_parts

    state = RuntimeState(
        messages=[state_message_from_parts("user", (TextPart(text="hi"),))],
        traces={"d1": {"agent_name": "member", "segments": []}},
        session_state={"kontext": {"version": 1}},
        usage=UsageSnapshot(last_turn_input_tokens=5, last_turn_output_tokens=2, context_tokens=7),
    )

    restored = RuntimeState.from_json(state.to_json())

    assert restored is not None
    assert serialize_messages(restored.messages) == serialize_messages(state.messages)
    assert restored.traces == state.traces
    assert restored.usage == state.usage
    assert RuntimeState.from_json('{"runs": []}') is None
    assert RuntimeState.from_json("not json") is None
