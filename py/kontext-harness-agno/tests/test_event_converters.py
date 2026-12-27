"""Token-usage mapping from Agno run events to the neutral SimpleRunEvent contract."""

from __future__ import annotations

from agno.metrics import MessageMetrics, RunMetrics
from agno.models.message import Message
from agno.run.agent import RunCompletedEvent, RunOutput

from kontext.harness.agno.event_converters import EventConverter
from kontext.harness.agno.system import _is_sub_agent_completion, _with_context_tokens
from kontext.harness.agno.usage import context_tokens_from_messages
from kontext.schema import (
    EventData,
    RunCompletedEventData,
    RunEvent,
    RunTokenUsage,
    RunUsageEventData,
    SimpleRunEvent,
)


def _completed_usage(event: SimpleRunEvent):
    event_data = event.event_data
    assert event_data is not None
    root = event_data.root
    assert isinstance(root, RunCompletedEventData)
    return root.usage


def test_run_completed_carries_token_usage_from_metrics() -> None:
    metrics = RunMetrics(
        input_tokens=1200,
        output_tokens=300,
        total_tokens=1500,
        cache_read_tokens=800,
        reasoning_tokens=40,
        cost=0.002,
    )
    events = EventConverter().to_simple_event(
        RunCompletedEvent(content="done", content_type="str", metrics=metrics)
    )

    assert len(events) == 1
    event = events[0]
    assert event.event_type == RunEvent.RUNCOMPLETED
    usage = _completed_usage(event)
    assert usage is not None
    assert usage.input_tokens == 1200
    assert usage.output_tokens == 300
    assert usage.total_tokens == 1500
    assert usage.cache_read_tokens == 800
    assert usage.cache_write_tokens is None
    assert usage.reasoning_tokens == 40
    assert usage.cost == 0.002

    payload = event.model_dump_json(by_alias=True, exclude_none=True)
    assert '"inputTokens":1200' in payload
    assert '"outputTokens":300' in payload


def test_run_completed_without_reported_usage_omits_usage() -> None:
    events = EventConverter().to_simple_event(
        RunCompletedEvent(content="done", content_type="str", metrics=RunMetrics())
    )

    assert _completed_usage(events[0]) is None


def test_run_output_completed_carries_token_usage() -> None:
    events = EventConverter().to_simple_event(
        RunOutput(content="done", metrics=RunMetrics(input_tokens=5, output_tokens=7))
    )

    usage = _completed_usage(events[0])
    assert usage is not None
    assert (usage.input_tokens, usage.output_tokens, usage.total_tokens) == (5, 7, 12)


def test_context_tokens_from_messages_uses_last_assistant_reply() -> None:
    messages = [
        Message(role="user", content="hi"),
        Message(
            role="assistant",
            content="first",
            metrics=MessageMetrics(input_tokens=400, output_tokens=50),
        ),
        Message(role="user", content="again"),
        Message(
            role="assistant",
            content="second",
            metrics=MessageMetrics(input_tokens=900, output_tokens=120),
        ),
        Message(role="user", content="next prompt is not sent yet"),
    ]

    assert context_tokens_from_messages(messages) == 1020


def test_context_tokens_from_messages_returns_none_without_usage() -> None:
    assert context_tokens_from_messages([Message(role="assistant", content="x")]) is None
    assert context_tokens_from_messages([]) is None


def test_run_output_carries_context_tokens_from_messages() -> None:
    messages = [
        Message(
            role="assistant",
            content="done",
            metrics=MessageMetrics(input_tokens=200, output_tokens=30),
        )
    ]
    events = EventConverter().to_simple_event(
        RunOutput(
            content="done",
            metrics=RunMetrics(input_tokens=200, output_tokens=30),
            messages=messages,
        )
    )

    usage = _completed_usage(events[0])
    assert usage is not None
    assert usage.context_tokens == 230


def test_with_context_tokens_attaches_context_occupancy() -> None:
    event = SimpleRunEvent(
        event_type=RunEvent.RUNCOMPLETED,
        event_data=EventData(
            root=RunCompletedEventData(
                usage=RunTokenUsage(input_tokens=10, output_tokens=5, total_tokens=15)
            )
        ),
    )

    enriched = _with_context_tokens(event, 1234)

    usage = _completed_usage(enriched)
    assert usage is not None
    assert usage.context_tokens == 1234
    assert (usage.input_tokens, usage.output_tokens) == (10, 5)

    bare = SimpleRunEvent(event_type=RunEvent.RUNCOMPLETED)
    assert _with_context_tokens(bare, 1234) is bare


def test_member_run_completion_carries_agent_attribution_and_is_not_root() -> None:
    from agno.run.agent import RunCompletedEvent

    events = EventConverter().to_simple_event(
        RunCompletedEvent(
            agent_id="member-sql",
            agent_name="SQL Agent",
            run_id="member-run-1",
            parent_run_id="coordinator-run-1",
            metrics=RunMetrics(input_tokens=680, output_tokens=70, total_tokens=750),
        )
    )

    root = events[0].event_data.root  # type: ignore[union-attr]
    assert isinstance(root, RunCompletedEventData)
    assert (root.agent_id, root.agent_name, root.parent_run_id) == (
        "member-sql",
        "SQL Agent",
        "coordinator-run-1",
    )
    assert root.usage is not None
    assert (root.usage.input_tokens, root.usage.output_tokens) == (680, 70)
    assert _is_sub_agent_completion(events[0]) is True


def test_root_run_completion_has_no_member_attribution() -> None:
    from agno.run.agent import RunCompletedEvent

    events = EventConverter().to_simple_event(
        RunCompletedEvent(
            agent_id="agent-1",
            agent_name="Coordinator",
            run_id="coordinator-run-1",
            metrics=RunMetrics(input_tokens=1200, output_tokens=80, total_tokens=1280),
        )
    )

    root = events[0].event_data.root  # type: ignore[union-attr]
    assert isinstance(root, RunCompletedEventData)
    assert root.agent_id is None
    assert root.agent_name is None
    assert root.parent_run_id is None
    assert _is_sub_agent_completion(events[0]) is False


def test_content_completed_step_marker_is_not_a_run_completion() -> None:
    from agno.run.agent import RunContentCompletedEvent

    events = EventConverter().to_simple_event(RunContentCompletedEvent(run_id="run-1"))

    assert events == []


def test_model_request_completed_maps_to_live_run_usage() -> None:
    from agno.run.agent import ModelRequestCompletedEvent

    events = EventConverter().to_simple_event(
        ModelRequestCompletedEvent(
            agent_id="agent-1",
            agent_name="Coordinator",
            run_id="run-1",
            input_tokens=100,
            output_tokens=20,
            total_tokens=120,
            cache_read_tokens=40,
            reasoning_tokens=5,
        )
    )

    assert len(events) == 1
    assert events[0].event_type is RunEvent.RUNUSAGE
    root = events[0].event_data.root  # type: ignore[union-attr]
    assert isinstance(root, RunUsageEventData)
    assert root.agent_id is None
    assert root.parent_run_id is None
    assert root.usage is not None
    assert (root.usage.input_tokens, root.usage.output_tokens) == (100, 20)
    assert root.usage.total_tokens == 120
    assert root.usage.cache_read_tokens == 40
    assert root.usage.reasoning_tokens == 5


def test_member_model_request_completed_carries_attribution() -> None:
    from agno.run.agent import ModelRequestCompletedEvent

    events = EventConverter().to_simple_event(
        ModelRequestCompletedEvent(
            agent_id="member-sql",
            agent_name="SQL Agent",
            run_id="member-run-1",
            parent_run_id="coordinator-run-1",
            input_tokens=50,
            output_tokens=10,
            total_tokens=60,
        )
    )

    root = events[0].event_data.root  # type: ignore[union-attr]
    assert isinstance(root, RunUsageEventData)
    assert (root.agent_id, root.agent_name, root.parent_run_id) == (
        "member-sql",
        "SQL Agent",
        "coordinator-run-1",
    )


def test_internal_model_and_unknown_events_are_not_surfaced() -> None:
    from agno.run.agent import ModelRequestCompletedEvent, ModelRequestStartedEvent

    converter = EventConverter()
    assert converter.to_simple_event(ModelRequestStartedEvent(run_id="run-1")) == []
    assert converter.to_simple_event(ModelRequestCompletedEvent(run_id="run-1")) == []
    assert converter.to_simple_event(object()) == []
