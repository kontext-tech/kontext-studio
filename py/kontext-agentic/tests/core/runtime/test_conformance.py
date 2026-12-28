"""Conformance suite for the in-repo agent runtime.

Runs the neutral runtime contracts against ``AgentRuntime`` with a scripted
``ModelClient`` — no framework SDK and no network.
"""

from __future__ import annotations

import pytest

from kontext.agentic.core.runtime import AgentRuntime
from kontext.common.constants import is_delegation_tool_name
from kontext.common.contracts import ModelUsage
from kontext.common.protocols import InMemorySessionPersistence
from kontext.schema import (
    ChatMessage,
    ChatToolCallSegment,
    RunCompletedEventData,
    RunEvent,
    RunUsageEventData,
)

from .harness import build_runtime, scripts_for
from .scenarios import (
    ModelStep,
    Scenario,
    ScenarioMember,
    assert_coordinator_delegation_contract,
    assert_coordinator_delegation_hitl_contract,
    assert_hitl_pause_and_resume_contract,
    assert_leaf_streaming_contract,
    assert_missing_argument_contract,
    assert_persistence_reflection_contract,
    assert_restart_recovery_contract,
    assert_tool_call_limit_contract,
    assert_tool_call_roundtrip_contract,
    collect_events,
    completed_tool_calls,
    event_types,
    make_scenario_tool,
    paused_tool_calls,
    resume_outputs,
)


@pytest.fixture(autouse=True)
def _full_tool_call_visibility(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROJECT_AGENT_TOOL_CALL_CLIENT_POLICY", "full")


def _builder():
    def build(scenario: Scenario) -> AgentRuntime:
        return build_runtime(scenario)

    return build


def _with_store_builder():
    def build_with_store(scenario: Scenario) -> tuple[AgentRuntime, InMemorySessionPersistence]:
        store = InMemorySessionPersistence()
        return build_runtime(scenario, store=store), store

    return build_with_store


async def test_leaf_streaming() -> None:
    await assert_leaf_streaming_contract(_builder())


async def test_tool_call_roundtrip() -> None:
    await assert_tool_call_roundtrip_contract(_builder())


async def test_missing_argument() -> None:
    await assert_missing_argument_contract(_builder())


async def test_tool_call_limit() -> None:
    await assert_tool_call_limit_contract(_builder(), limit=1)


async def test_hitl_pause_and_resume() -> None:
    await assert_hitl_pause_and_resume_contract(_builder())


async def test_persistence_reflection() -> None:
    await assert_persistence_reflection_contract(_with_store_builder())


async def test_coordinator_delegation() -> None:
    await assert_coordinator_delegation_contract(_with_store_builder())


async def test_coordinator_delegation_hitl() -> None:
    await assert_coordinator_delegation_hitl_contract(_with_store_builder())


async def test_restart_recovery() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    initial_script = (
        ModelStep.call("conf_execute_python_code", notebook_id="nb-9"),
        ModelStep.done(),
    )
    scenario = Scenario(
        name="restart-recovery",
        session_id="restart-recovery-session",
        tools=(make_scenario_tool(recorded, "conf_execute_python_code", external_execution=True),),
        script=initial_script,
        recorded_calls=recorded,
    )
    build_count = {"n": 0}

    def build() -> AgentRuntime:
        build_count["n"] += 1
        script = initial_script if build_count["n"] == 1 else (ModelStep.done(),)
        return build_runtime(
            scenario,
            store=store,
            scripts=scripts_for(scenario, coordinator_script=script),
        )

    await assert_restart_recovery_contract(build)


async def test_delegation_restart_recovery() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    member = ScenarioMember(
        name="member-1",
        tools=(make_scenario_tool(recorded, "conf_member_python", external_execution=True),),
        script=(
            ModelStep.call("conf_member_python", notebook_id="nb-1"),
            ModelStep.done("Member finished."),
        ),
    )
    scenario = Scenario(
        name="delegation-restart",
        session_id="delegation-restart-session",
        members=(member,),
        script=(
            ModelStep.delegate(member.name, "Execute the notebook block."),
            ModelStep.done("Coordinator done."),
        ),
        recorded_calls=recorded,
    )
    first = build_runtime(scenario, store=store)
    pause_events = await collect_events(first, scenario)
    assert RunEvent.RUNPAUSED in event_types(pause_events), event_types(pause_events)
    paused_calls = paused_tool_calls(pause_events)
    assert paused_calls and paused_calls[0].tool_name == "conf_member_python"
    assert paused_calls[0].tool_call_id

    recovery = build_runtime(
        scenario,
        store=store,
        scripts={
            scenario.instruction: [ModelStep.done("Coordinator done.")],
            member.instruction: [ModelStep.done("Member finished.")],
        },
    )
    resumed = await collect_events(
        recovery,
        scenario,
        tool_outputs=resume_outputs(paused_calls, result='{"success": true}'),
    )
    resumed_types = event_types(resumed)
    assert RunEvent.RUNCOMPLETED in resumed_types, resumed_types
    assert RunEvent.RUNERROR not in resumed_types, resumed_types
    assert RunEvent.RUNPAUSED not in resumed_types, resumed_types


async def test_delegation_persists_nested_trace() -> None:
    store = InMemorySessionPersistence()
    recorded: list[str] = []
    member = ScenarioMember(
        name="member-1",
        tools=(make_scenario_tool(recorded, "conf_member_lookup"),),
        script=(
            ModelStep.call("conf_member_lookup", query="sales"),
            ModelStep.done("Member finished."),
        ),
    )
    scenario = Scenario(
        name="delegation-trace",
        session_id="delegation-trace-session",
        members=(member,),
        script=(
            ModelStep.delegate(member.name, "Look up sales."),
            ModelStep.done("Coordinator done."),
        ),
        recorded_calls=recorded,
    )
    system = build_runtime(scenario, store=store)
    events = await collect_events(system, scenario)

    delegation_calls = [
        call for call in completed_tool_calls(events) if is_delegation_tool_name(call.tool_name)
    ]
    assert delegation_calls and delegation_calls[0].tool_call_id

    records = await store.list_messages(scenario.session_id)
    messages = [ChatMessage.model_validate_json(record.message_json) for record in records]
    nested = [
        segment.root
        for message in messages
        for segment in message.segments
        if isinstance(segment.root, ChatToolCallSegment)
        and segment.root.parent_id == delegation_calls[0].tool_call_id
    ]
    assert any(segment.tool_name == "conf_member_lookup" for segment in nested), nested


async def test_delegation_streams_member_usage_attribution() -> None:
    recorded: list[str] = []
    member = ScenarioMember(
        name="member-1",
        tools=(make_scenario_tool(recorded, "conf_member_lookup"),),
        script=(
            ModelStep.call("conf_member_lookup", query="sales"),
            ModelStep.done("Member finished."),
        ),
    )
    scenario = Scenario(
        name="delegation-usage",
        session_id="delegation-usage-session",
        members=(member,),
        script=(
            ModelStep.delegate(member.name, "Look up sales."),
            ModelStep.done("Coordinator done."),
        ),
        recorded_calls=recorded,
    )
    system = build_runtime(
        scenario,
        default_usage=ModelUsage(input_tokens=12, output_tokens=3, total_tokens=15),
    )
    events = await collect_events(system, scenario)

    member_completions = [
        event.event_data.root
        for event in events
        if event.event_type == RunEvent.RUNCOMPLETED
        and event.event_data is not None
        and isinstance(event.event_data.root, RunCompletedEventData)
        and event.event_data.root.parent_run_id
    ]
    assert member_completions, [event.event_type for event in events]
    root = member_completions[0]
    assert root.agent_id == "agent-1-member-1"
    assert root.agent_name == "member-1"
    assert root.usage is not None
    assert root.usage.input_tokens and root.usage.input_tokens > 0
    assert root.usage.output_tokens and root.usage.output_tokens > 0

    usage_events = [
        event.event_data.root
        for event in events
        if event.event_type == RunEvent.RUNUSAGE
        and event.event_data is not None
        and isinstance(event.event_data.root, RunUsageEventData)
    ]
    assert usage_events, [event.event_type for event in events]
    member_usage = [data for data in usage_events if data.parent_run_id]
    root_usage = [data for data in usage_events if not data.parent_run_id]
    assert member_usage, "member model calls must stream attribution"
    assert member_usage[0].agent_id == "agent-1-member-1"
    assert root_usage, "coordinator model calls must stream usage"
    assert root_usage[0].usage is not None
    assert root_usage[0].usage.input_tokens and root_usage[0].usage.input_tokens > 0
