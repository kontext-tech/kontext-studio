"""Focused behavior tests for the in-repo agent runtime."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import pytest

from kontext.agentic.core import RuntimeToolContext, StreamOptions
from kontext.agentic.core.runtime import AgentRuntime
from kontext.agentic.core.runtime.compaction import (
    SUMMARY_SYSTEM_PROMPT,
    build_summary_request,
    compaction_threshold,
    plan_compaction,
    render_transcript,
)
from kontext.agentic.core.runtime.state import RuntimeState, StateMessage, serialize_messages
from kontext.agentic.core.shared_session_store import SharedSessionStore
from kontext.agentic.core.tools import tool_meta
from kontext.common.contracts import (
    AgentConfig,
    CompactionSettings,
    ModelUsage,
    TextPart,
    ToolCallPart,
    ToolResultPart,
)
from kontext.common.jobs.trigger_actor import agent_actor
from kontext.common.protocols import InMemorySessionPersistence
from kontext.schema import (
    ArtifactOrigin,
    ArtifactProvenance,
    ArtifactType,
    ChatMessage,
    ChatMessageType,
    ChatToolCallSegment,
    DiscoveryResult,
    EventData,
    PythonExecutionResult,
    PythonSavedTable,
    RunEvent,
    RunTokenUsage,
    RunUsageEventData,
    SimpleRunEvent,
    ToolCall,
    ToolCallCompletedEventData,
    ToolCallResult,
    ToolCallStartedEventData,
)

from .harness import build_runtime, scripts_for
from .scenarios import (
    ModelStep,
    Scenario,
    ScenarioMember,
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
            options=StreamOptions(tool_outputs=tool_outputs),
        )
    ]


@pytest.fixture(autouse=True)
def _full_tool_call_visibility(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROJECT_AGENT_TOOL_CALL_CLIENT_POLICY", "full")


async def test_completed_metadata_with_usage() -> None:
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

    completed = events[-1]
    assert completed.event_type is RunEvent.RUNCOMPLETED
    assert completed.content == "Hi"
    assert completed.done is True
    assert completed.event_data is not None
    completed_data = completed.event_data.root
    assert isinstance(completed_data, RunUsageEventData)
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
    assert isinstance(completed.event_data.root, RunUsageEventData)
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
        summary_usage=ModelUsage(input_tokens=7, output_tokens=2, total_tokens=9),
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
    assert third[-1].event_data is not None
    completed_usage = third[-1].event_data.root.usage  # type: ignore[union-attr]
    assert completed_usage is not None
    assert (completed_usage.input_tokens, completed_usage.output_tokens) == (7, 2)
    assert len(client.summary_requests) == 1
    assert client.summary_requests[0].system == SUMMARY_SYSTEM_PROMPT

    state_json = await store.load_runtime_state("overflow-session")
    assert state_json is not None
    state = json.loads(state_json)
    assert state["compaction"]["folded_message_count"] == 2
    assert state["compaction"]["summary"] == "Compacted earlier turns."


async def test_member_compaction_state_survives_pause_resume() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    member = ScenarioMember(
        name="member-1",
        tools=(
            make_scenario_tool(recorded, "conf_member_discover"),
            make_scenario_tool(recorded, "conf_member_query"),
            make_scenario_tool(recorded, "conf_member_python", external_execution=True),
        ),
        script=(
            ModelStep(
                tool_name="conf_member_discover",
                arguments={"query": "a"},
                usage=ModelUsage(input_tokens=700, output_tokens=100, total_tokens=800),
            ),
            ModelStep(
                tool_name="conf_member_query",
                arguments={"query": "b"},
                usage=ModelUsage(input_tokens=700, output_tokens=100, total_tokens=800),
            ),
            ModelStep(
                tool_name="conf_member_python",
                arguments={"query": "c"},
                usage=ModelUsage(input_tokens=5, output_tokens=5, total_tokens=10),
            ),
            ModelStep.done("member done"),
        ),
    )
    scenario = Scenario(
        name="member-compaction-pause",
        session_id="member-compaction-session",
        members=(member,),
        script=(
            ModelStep.delegate(member.name, "Do the delegated work."),
            ModelStep.done("coordinator done"),
        ),
        recorded_calls=recorded,
    )
    config = AgentConfig(
        summary=False,
        compaction=CompactionSettings(
            enabled=True, trigger_ratio=0.8, retain_turns=1, recover_on_overflow=False
        ),
    )
    client = ScriptedModelClient(scripts_for(scenario), summary_text="Member folded steps.")
    runtime = build_runtime(
        scenario,
        store=store,
        config=config,
        context_window=1000,
        client=client,
    )

    first = await collect_events(runtime, scenario)
    paused = paused_tool_calls(first)
    assert paused and paused[0].tool_name == "conf_member_python"
    assert len(client.summary_requests) == 1

    paused_state = json.loads(await store.load_runtime_state(scenario.session_id) or "{}")
    delegation = paused_state["pause"]["delegation"]
    assert delegation["compaction"]["folded_message_count"] == 3
    assert delegation["compaction"]["summary"] == "Member folded steps."

    resumed = await collect_events(
        runtime,
        scenario,
        tool_outputs=[
            ToolCall(
                tool_call_id=paused[0].tool_call_id,
                tool_name=paused[0].tool_name,
                result=ToolCallResult(root='{"success": true}'),
            )
        ],
    )
    assert resumed[-1].event_type is RunEvent.RUNCOMPLETED

    member_requests = [
        request
        for request in client.requests
        if (request.system or "").startswith(member.instruction)
    ]
    assert len(member_requests) == 4
    resumed_request = member_requests[-1]
    resumed_parts: list[str] = []
    for message in resumed_request.messages:
        for part in message.parts:
            if isinstance(part, TextPart):
                resumed_parts.append(part.text)
            elif isinstance(part, ToolCallPart):
                resumed_parts.append(part.tool_name)
            elif isinstance(part, ToolResultPart):
                resumed_parts.append(part.content or "")
    resumed_text = "\n".join(resumed_parts)
    assert "Summary of earlier conversation:\nMember folded steps." in resumed_text
    assert "conf_member_query" in resumed_text
    assert "conf_member_discover" not in resumed_text
    assert len(client.summary_requests) == 1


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

    zero_retain = plan_compaction(messages, retain_turns=0)
    assert zero_retain is not None and zero_retain.fold_until == 4

    # A long single turn folds its own older assistant/tool groups while the
    # user request and the retained recent groups stay verbatim.
    def tool(call_id: str) -> StateMessage:
        return state_message_from_parts(
            "tool",
            (
                ToolResultPart(
                    tool_call_id=call_id,
                    tool_name="search",
                    content='{"success": true}',
                ),
            ),
        )

    def assistant_tool(call_id: str) -> StateMessage:
        return state_message_from_parts(
            "assistant",
            (ToolCallPart(tool_call_id=call_id, tool_name="search", arguments={}),),
        )

    long_run = [
        user("goal"),
        assistant_tool("c1"),
        tool("c1"),
        assistant_tool("c2"),
        tool("c2"),
        assistant_tool("c3"),
        tool("c3"),
    ]
    current_plan = plan_compaction(long_run, retain_turns=1)
    assert current_plan is not None
    assert current_plan.fold_until == 5
    assert "User: goal" in render_transcript(current_plan.messages_to_fold)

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


async def test_typed_tool_results_surface_failures_without_crashing() -> None:
    def discover(query: str) -> str:
        return DiscoveryResult(
            success=query != "missing", message="queried", query=query
        ).model_dump_json(by_alias=True, exclude_none=True)

    decorated = tool_meta(
        name="conf_discover", result_class=DiscoveryResult, description="discover"
    )(discover)
    scenario = _leaf_scenario(
        (
            ModelStep.call("conf_discover", query="sales"),
            ModelStep.call("conf_discover", query="missing"),
            ModelStep.done("done"),
        ),
        tools=(ScenarioTool(name="conf_discover", callable=decorated),),
        session_id="typed-tool-session",
    )
    store = InMemorySessionPersistence()

    events = await collect_events(build_runtime(scenario, store=store), scenario)

    assert events[-1].event_type is RunEvent.RUNCOMPLETED
    calls = completed_tool_calls(events)
    assert [call.tool_call_error for call in calls] == [None, "queried"]
    assert calls[0].result is not None
    assert isinstance(calls[0].result.root, DiscoveryResult)
    assert calls[0].result.root.success is True
    assert calls[1].result is not None
    assert isinstance(calls[1].result.root, DiscoveryResult)
    assert calls[1].result.root.success is False

    records = await store.list_messages("typed-tool-session")
    messages = [ChatMessage.model_validate_json(record.message_json) for record in records]
    tool_segments = [
        segment.root
        for message in messages
        for segment in message.segments
        if isinstance(segment.root, ChatToolCallSegment)
    ]
    assert any(seg.tool_call_error == "queried" for seg in tool_segments)


async def test_tool_call_limit_emits_started_and_failed_completion() -> None:
    recorded: list[str] = []
    scenario = Scenario(
        name="limit-events",
        session_id="limit-events-session",
        tools=(make_scenario_tool(recorded, "conf_search_catalog"),),
        script=(
            ModelStep.call("conf_search_catalog", query="a"),
            ModelStep.call("conf_search_catalog", query="b"),
            ModelStep.done(),
        ),
        tool_call_limit=1,
        recorded_calls=recorded,
    )

    events = await collect_events(build_runtime(scenario), scenario)

    started = [e for e in events if e.event_type is RunEvent.TOOLCALLSTARTED]
    completed = [e for e in events if e.event_type is RunEvent.TOOLCALLCOMPLETED]
    assert len(started) == 2
    assert len(completed) == 2
    last_tool = completed[-1].event_data.root.tool  # type: ignore[union-attr]
    assert last_tool is not None
    assert last_tool.tool_call_error is not None
    assert "limit" in last_tool.tool_call_error
    assert recorded == ["conf_search_catalog"]


async def test_usage_accumulates_across_pause_and_resume() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    scenario = Scenario(
        name="pause-usage",
        session_id="pause-usage-session",
        tools=(make_scenario_tool(recorded, "conf_external_usage", external_execution=True),),
        script=(
            ModelStep.call("conf_external_usage", query="x"),
            ModelStep.done("finished"),
        ),
        recorded_calls=recorded,
    )
    runtime = build_runtime(
        scenario,
        store=store,
        default_usage=ModelUsage(input_tokens=10, output_tokens=5, total_tokens=15),
    )

    first = await collect_events(runtime, scenario)
    paused = paused_tool_calls(first)
    assert paused
    paused_state = json.loads(await store.load_runtime_state("pause-usage-session") or "{}")
    assert paused_state["pause"]["usage"]["input_tokens"] == 10
    assert paused_state["pause"]["usage"]["output_tokens"] == 5

    resumed = await collect_events(
        runtime,
        scenario,
        tool_outputs=[
            ToolCall(
                tool_call_id=paused[0].tool_call_id,
                tool_name="conf_external_usage",
                result=ToolCallResult(root='{"success": true}'),
            )
        ],
    )
    assert resumed[-1].event_type is RunEvent.RUNCOMPLETED
    assert resumed[-1].event_data is not None
    completed = resumed[-1].event_data.root
    assert isinstance(completed, RunUsageEventData)
    assert completed.usage is not None
    assert (
        completed.usage.input_tokens,
        completed.usage.output_tokens,
        completed.usage.total_tokens,
        completed.usage.context_tokens,
    ) == (20, 10, 30, 15)


async def test_resume_with_unmatched_outputs_returns_error() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    scenario = Scenario(
        name="resume-mismatch",
        session_id="resume-mismatch-session",
        tools=(make_scenario_tool(recorded, "conf_external_mismatch", external_execution=True),),
        script=(ModelStep.call("conf_external_mismatch", query="x"), ModelStep.done("never")),
        recorded_calls=recorded,
    )
    runtime = build_runtime(scenario, store=store)

    first = await collect_events(runtime, scenario)
    assert paused_tool_calls(first)
    resumed = await collect_events(
        runtime,
        scenario,
        tool_outputs=[
            ToolCall(
                tool_call_id="wrong-call-id",
                tool_name="conf_external_mismatch",
                result=ToolCallResult(root='{"success": true}'),
            )
        ],
    )

    assert resumed[-1].event_type is RunEvent.RUNERROR
    assert resumed[-1].error_details is not None
    assert "do not match" in resumed[-1].error_details
    state = json.loads(await store.load_runtime_state("resume-mismatch-session") or "{}")
    assert state["pause"] is None


async def test_resume_with_mismatched_run_id_returns_error() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    scenario = Scenario(
        name="resume-run-id-mismatch",
        session_id="resume-run-id-session",
        tools=(make_scenario_tool(recorded, "conf_external_run_id", external_execution=True),),
        script=(ModelStep.call("conf_external_run_id", query="x"), ModelStep.done("never")),
        recorded_calls=recorded,
    )
    runtime = build_runtime(scenario, store=store)

    first = await collect_events(runtime, scenario)
    paused = paused_tool_calls(first)
    paused_event = next(e for e in first if e.event_type is RunEvent.RUNPAUSED)
    assert paused
    assert paused_event.event_data is not None
    resume_run_id = paused_event.event_data.root.run_id  # type: ignore[union-attr]
    output = ToolCall(
        tool_call_id=paused[0].tool_call_id,
        tool_name="conf_external_run_id",
        result=ToolCallResult(root='{"success": true}'),
    )

    mismatched = [
        event
        async for event in runtime.stream_response(
            "",
            session_id="resume-run-id-session",
            options=StreamOptions(tool_outputs=[output], run_id="different-run"),
        )
    ]

    assert mismatched[-1].event_type is RunEvent.RUNERROR
    assert mismatched[-1].error_details is not None
    assert "different run" in mismatched[-1].error_details

    resumed = [
        event
        async for event in runtime.stream_response(
            "",
            session_id="resume-run-id-session",
            options=StreamOptions(tool_outputs=[output], run_id=resume_run_id),
        )
    ]
    assert resumed[-1].event_type is RunEvent.RUNCOMPLETED


async def test_delegation_pause_records_skipped_sibling_results() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    member = ScenarioMember(
        name="member-1",
        tools=(make_scenario_tool(recorded, "conf_member_external", external_execution=True),),
        script=(
            ModelStep.call("conf_member_external", query="member"),
            ModelStep.done("member done"),
        ),
    )
    scenario = Scenario(
        name="delegation-sibling-pause",
        session_id="delegation-sibling-session",
        tools=(make_scenario_tool(recorded, "conf_sibling_tool"),),
        members=(member,),
        script=(
            ModelStep(
                tool_calls=(
                    ("delegate_task_to_member", {"member_id": "member-1", "task": "run"}),
                    ("conf_sibling_tool", {"query": "sibling"}),
                )
            ),
            ModelStep.done("coordinator done"),
        ),
        recorded_calls=recorded,
    )
    runtime = build_runtime(scenario, store=store)

    first = await collect_events(runtime, scenario)
    paused = paused_tool_calls(first)
    assert paused
    assert "conf_sibling_tool" not in recorded

    paused_state = json.loads(await store.load_runtime_state("delegation-sibling-session") or "{}")
    tool_results = {
        part["tool_call_id"]: part
        for message in paused_state["messages"]
        if message["role"] == "tool"
        for part in message["parts"]
        if part["type"] == "tool_result"
    }
    assistant_calls = [
        part
        for message in paused_state["messages"]
        if message["role"] == "assistant"
        for part in message["parts"]
        if part["type"] == "tool_call"
    ]
    assert len(assistant_calls) == 2
    sibling_call = next(
        call for call in assistant_calls if call["tool_name"] == "conf_sibling_tool"
    )
    assert sibling_call["tool_call_id"] in tool_results
    sibling_result = tool_results[sibling_call["tool_call_id"]]
    assert sibling_result["is_error"] is True
    assert "paused" in sibling_result["content"]

    resumed = await collect_events(
        runtime,
        scenario,
        tool_outputs=[
            ToolCall(
                tool_call_id=paused[0].tool_call_id,
                tool_name=paused[0].tool_name,
                result=ToolCallResult(root='{"success": true}'),
            )
        ],
    )
    assert resumed[-1].event_type is RunEvent.RUNCOMPLETED
    final_state = json.loads(await store.load_runtime_state("delegation-sibling-session") or "{}")
    final_results = {
        part["tool_call_id"]
        for message in final_state["messages"]
        if message["role"] == "tool"
        for part in message["parts"]
        if part["type"] == "tool_result"
    }
    final_calls = {
        part["tool_call_id"]
        for message in final_state["messages"]
        if message["role"] == "assistant"
        for part in message["parts"]
        if part["type"] == "tool_call"
    }
    assert final_calls <= final_results


async def test_error_repairs_unanswered_tool_calls_and_next_turn_recovers() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    scenario = Scenario(
        name="error-repair",
        session_id="error-repair-session",
        tools=(make_scenario_tool(recorded, "conf_external_repair", external_execution=True),),
        script=(
            ModelStep.call("conf_external_repair", query="x"),
            ModelStep.done("recovered"),
        ),
        recorded_calls=recorded,
    )
    runtime = build_runtime(scenario, store=store)

    first = await collect_events(runtime, scenario)
    assert paused_tool_calls(first)
    failed = await collect_events(
        runtime,
        scenario,
        tool_outputs=[
            ToolCall(
                tool_call_id="wrong-id",
                tool_name="conf_external_repair",
                result=ToolCallResult(root='{"success": true}'),
            )
        ],
    )
    assert failed[-1].event_type is RunEvent.RUNERROR

    state = json.loads(await store.load_runtime_state("error-repair-session") or "{}")
    assistant_calls = [
        part
        for message in state["messages"]
        if message["role"] == "assistant"
        for part in message["parts"]
        if part["type"] == "tool_call"
    ]
    tool_results = {
        part["tool_call_id"]: part
        for message in state["messages"]
        if message["role"] == "tool"
        for part in message["parts"]
        if part["type"] == "tool_result"
    }
    assert assistant_calls
    assert all(call["tool_call_id"] in tool_results for call in assistant_calls)
    assert all(result["is_error"] is True for result in tool_results.values())

    next_turn = await _events(runtime, scenario, message="try again")
    assert next_turn[-1].event_type is RunEvent.RUNCOMPLETED
    assert next_turn[-1].content == "recovered"


async def test_new_message_clears_pause_and_repairs_pending_tool_calls() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    scenario = Scenario(
        name="new-message-after-pause",
        session_id="new-message-after-pause-session",
        tools=(make_scenario_tool(recorded, "conf_external_pending", external_execution=True),),
        script=(
            ModelStep.call("conf_external_pending", query="x"),
            ModelStep.done("fresh answer"),
        ),
        recorded_calls=recorded,
    )
    runtime = build_runtime(scenario, store=store)

    first = await collect_events(runtime, scenario)
    assert paused_tool_calls(first)
    next_turn = await _events(runtime, scenario, message="new request")
    assert next_turn[-1].event_type is RunEvent.RUNCOMPLETED
    state = json.loads(await store.load_runtime_state("new-message-after-pause-session") or "{}")
    result_ids = {
        part["tool_call_id"]
        for message in state["messages"]
        if message["role"] == "tool"
        for part in message["parts"]
        if part["type"] == "tool_result"
    }
    call_ids = {
        part["tool_call_id"]
        for message in state["messages"]
        if message["role"] == "assistant"
        for part in message["parts"]
        if part["type"] == "tool_call"
    }
    assert call_ids <= result_ids


async def test_model_cannot_override_injected_runtime_context() -> None:
    recorded: list[str] = []

    def inspect_context(query: str, run_context: RuntimeToolContext | None = None) -> str:
        recorded.append(type(run_context).__name__)
        assert run_context is not None
        assert isinstance(getattr(run_context, "session_state", None), dict)
        return json.dumps({"success": True, "message": "context ok"})

    decorated = tool_meta(name="conf_runtime_context", description="ctx")(inspect_context)
    scenario = _leaf_scenario(
        (
            ModelStep.call(
                "conf_runtime_context",
                query="x",
                run_context={"overridden": True},
            ),
            ModelStep.done("ok"),
        ),
        tools=(ScenarioTool(name="conf_runtime_context", callable=decorated),),
        session_id="runtime-context-session",
    )

    events = await collect_events(build_runtime(scenario), scenario)

    assert recorded == ["RuntimeToolContextImpl"]
    calls = completed_tool_calls(events)
    assert calls and calls[0].tool_call_error is None
    assert events[-1].event_type is RunEvent.RUNCOMPLETED


def test_serialized_usage_events_parse_to_shared_usage_payload() -> None:
    for event_type in (RunEvent.RUNUSAGE, RunEvent.RUNCOMPLETED):
        event = SimpleRunEvent(
            event_type=event_type,
            event_data=EventData(
                root=RunUsageEventData(usage=RunTokenUsage(input_tokens=3, output_tokens=2))
            ),
        )

        parsed = SimpleRunEvent.from_json(event.model_dump_json(by_alias=True, exclude_none=True))

        assert parsed.event_type is event_type
        assert parsed.event_data is not None
        assert isinstance(parsed.event_data.root, RunUsageEventData)
        assert parsed.event_data.root.usage is not None
        assert parsed.event_data.root.usage.input_tokens == 3


async def test_repeated_tool_call_nudges_then_stops_without_executing() -> None:
    recorded: list[str] = []
    tool = make_scenario_tool(recorded, "conf_repeat")
    scenario = Scenario(
        name="loop-guard",
        session_id="loop-session",
        tools=(tool,),
        script=(
            *(ModelStep.call("conf_repeat", query="same") for _ in range(5)),
            ModelStep.done("never reached"),
        ),
        recorded_calls=recorded,
    )
    client = ScriptedModelClient(scripts_for(scenario))
    runtime = build_runtime(scenario, client=client)

    events = await collect_events(runtime, scenario)

    assert events[-1].event_type is RunEvent.RUNERROR
    assert events[-1].error_details is not None
    assert "repeated identical tool call 'conf_repeat'" in events[-1].error_details
    assert len(recorded) == 4
    assert any(
        "Runtime guard notice" in (request.system or "") and "conf_repeat" in (request.system or "")
        for request in client.requests[3:]
    )


async def test_delegated_member_error_keeps_partial_trace() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    member = ScenarioMember(
        name="member-1",
        tools=(make_scenario_tool(recorded, "conf_member_discover"),),
        script=(
            ModelStep.call("conf_member_discover", query="a"),
            ModelStep(fail_kind="invalid_request", fail_message="member failed"),
        ),
    )
    scenario = Scenario(
        name="member-trace",
        session_id="member-trace-session",
        members=(member,),
        script=(
            ModelStep.delegate(member.name, "Do the delegated work."),
            ModelStep.done("coordinator done"),
        ),
        recorded_calls=recorded,
    )
    runtime = build_runtime(scenario, store=store)

    events = await collect_events(runtime, scenario)

    assert events[-1].event_type is RunEvent.RUNERROR
    state = json.loads(await store.load_runtime_state("member-trace-session") or "{}")
    assert len(state["traces"]) == 1
    trace = next(iter(state["traces"].values()))
    assert "conf_member_discover" in json.dumps(trace)
    delegation_completion = [
        call
        for call in completed_tool_calls(events)
        if call.tool_call_error and "member failed" in call.tool_call_error
    ]
    assert delegation_completion
    assert state["messages"][-1]["role"] == "tool"


async def test_local_estimate_triggers_proactive_compaction_without_provider_usage() -> None:
    store = InMemorySessionPersistence()
    config = AgentConfig(
        summary=False,
        compaction=CompactionSettings(
            enabled=True, trigger_ratio=0.5, retain_turns=0, recover_on_overflow=False
        ),
    )
    scenario = _leaf_scenario(
        (ModelStep.done("one"), ModelStep.done("two")),
        session_id="estimate-compaction-session",
    )
    client = ScriptedModelClient(
        scripts_for(scenario),
        summary_text="Earlier turns summarized.",
        default_usage=None,
    )
    runtime = build_runtime(
        scenario,
        store=store,
        config=config,
        context_window=400,
        client=client,
    )

    first = await _events(runtime, scenario, message="first " + "alpha " * 400)
    assert first[-1].event_type is RunEvent.RUNCOMPLETED
    assert client.summary_requests == []

    second = await _events(runtime, scenario, message="second")
    assert second[-1].event_type is RunEvent.RUNCOMPLETED
    assert len(client.summary_requests) == 1

    state = json.loads(await store.load_runtime_state("estimate-compaction-session") or "{}")
    assert state["compaction"]["summary"] == "Earlier turns summarized."


async def test_silent_truncation_compacts_and_retries_once() -> None:
    store = InMemorySessionPersistence()
    config = AgentConfig(
        summary=False,
        compaction=CompactionSettings(
            enabled=True, trigger_ratio=0.99, retain_turns=0, recover_on_overflow=True
        ),
    )
    scenario = _leaf_scenario(
        (
            ModelStep.done("one"),
            ModelStep(
                final_text="truncated response",
                usage=ModelUsage(input_tokens=40, output_tokens=5, total_tokens=45),
            ),
            ModelStep.done("good"),
        ),
        session_id="truncation-retry-session",
    )
    client = ScriptedModelClient(scripts_for(scenario), summary_text="Compacted.")
    runtime = build_runtime(
        scenario,
        store=store,
        config=config,
        context_window=20000,
        client=client,
    )

    first = await _events(runtime, scenario, message="first " + "alpha " * 700)
    assert first[-1].event_type is RunEvent.RUNCOMPLETED

    second = await _events(runtime, scenario, message="second")
    assert second[-1].event_type is RunEvent.RUNCOMPLETED
    assert second[-1].content == "good"
    assert len(client.summary_requests) == 1


async def test_silent_truncation_without_foldable_history_fails_clearly() -> None:
    scenario = _leaf_scenario(
        (
            ModelStep(
                final_text="truncated response",
                usage=ModelUsage(input_tokens=40, output_tokens=5, total_tokens=45),
            ),
        ),
        session_id="truncation-error-session",
    )
    client = ScriptedModelClient(scripts_for(scenario))
    runtime = build_runtime(scenario, context_window=20000, client=client)

    events = await _events(runtime, scenario, message="first " + "alpha " * 700)

    assert events[-1].event_type is RunEvent.RUNERROR
    assert events[-1].error_details is not None
    assert "truncated the prompt" in events[-1].error_details
    assert client.summary_requests == []


async def test_error_run_persists_usage_snapshot() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    scenario = _leaf_scenario(
        (
            ModelStep(
                tool_name="conf_usage_tool",
                arguments={"query": "x"},
                usage=ModelUsage(input_tokens=120, output_tokens=30, total_tokens=150),
            ),
            ModelStep(fail_kind="invalid_request", fail_message="boom"),
        ),
        session_id="error-usage-session",
        tools=(make_scenario_tool(recorded, "conf_usage_tool"),),
    )
    runtime = build_runtime(scenario, store=store)

    events = await collect_events(runtime, scenario)

    assert events[-1].event_type is RunEvent.RUNERROR
    state = json.loads(await store.load_runtime_state("error-usage-session") or "{}")
    assert state["usage"] == {
        "last_turn_input_tokens": 120,
        "last_turn_output_tokens": 30,
        "context_tokens": 150,
    }
    assert state["messages"][-1]["role"] == "tool"


async def test_moderate_estimate_overcount_does_not_mark_truncation() -> None:
    scenario = _leaf_scenario(
        (
            ModelStep(
                final_text="ok",
                usage=ModelUsage(input_tokens=690, output_tokens=20, total_tokens=710),
            ),
        ),
        session_id="overcount-session",
    )
    runtime = build_runtime(scenario, context_window=20000)

    events = await _events(runtime, scenario, message="first " + "alpha " * 700)

    assert events[-1].event_type is RunEvent.RUNCOMPLETED
    assert events[-1].content == "ok"
