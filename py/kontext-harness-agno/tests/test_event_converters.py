"""Token-usage mapping from Agno run events to the neutral SimpleRunEvent contract."""

from __future__ import annotations

from agno.metrics import RunMetrics
from agno.run.agent import RunCompletedEvent, RunOutput

from kontext.harness.agno.event_converters import EventConverter
from kontext.schema import RunCompletedEventData, RunEvent, SimpleRunEvent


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
