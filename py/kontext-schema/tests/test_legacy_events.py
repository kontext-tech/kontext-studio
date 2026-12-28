from __future__ import annotations

import json

from kontext.schema import RunEvent, parse_run_event_json


def test_legacy_event_names_map_to_new_vocabulary() -> None:
    content = parse_run_event_json(
        json.dumps({"eventType": "RunContent", "content": "hi", "reasoning": "plan"})
    )
    assert content is not None
    assert content.event_type is RunEvent.CONTENTDELTA
    assert content.content == "hi"
    assert content.reasoning == "plan"

    completed = parse_run_event_json(
        json.dumps({"eventType": "RunCompleted", "done": True, "eventData": {"contentType": "str"}})
    )
    assert completed is not None
    assert completed.event_type is RunEvent.RUNCOMPLETED

    tool = parse_run_event_json(
        json.dumps(
            {
                "eventType": "ToolCallCompleted",
                "eventData": {"tool": {"toolCallId": "c1", "toolName": "search"}},
            }
        )
    )
    assert tool is not None
    assert tool.event_type is RunEvent.TOOLCALLCOMPLETED


def test_dropped_legacy_events_return_none() -> None:
    for event_type in (
        "RunIntermediateContent",
        "RunContinued",
        "RunCancelled",
        "ReasoningStarted",
        "ReasoningStep",
        "ReasoningCompleted",
        "CustomEvent",
    ):
        assert parse_run_event_json(json.dumps({"eventType": event_type})) is None


def test_current_vocabulary_parses_directly() -> None:
    event = parse_run_event_json(
        json.dumps(
            {"eventType": "content_delta", "content": "hi", "eventData": {"contentType": "str"}}
        )
    )

    assert event is not None
    assert event.event_type is RunEvent.CONTENTDELTA
    assert event.content == "hi"


def test_invalid_payloads_return_none() -> None:
    assert parse_run_event_json("not json") is None
    assert parse_run_event_json("[]") is None
    assert parse_run_event_json(json.dumps({"content": "missing type"})) is None
    assert parse_run_event_json(json.dumps({"eventType": "unknown_event"})) is None
