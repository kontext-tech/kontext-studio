"""Parsing persisted run events, including the pre-DIY event vocabulary.

Execution-run logs persisted before the event-vocabulary cleanup store
PascalCase ``eventType`` values (``RunContent``, ``ToolCallCompleted``, ...).
New logs use lower_snake_case values. This hand-written module maps the legacy
names before validating with ``SimpleRunEvent`` and returns ``None`` for event
types the new vocabulary dropped.
"""

from __future__ import annotations

import json
from typing import Any

from ._generated import SimpleRunEvent

__all__ = ["LEGACY_RUN_EVENT_NAMES", "parse_run_event_json"]

LEGACY_RUN_EVENT_NAMES: dict[str, str] = {
    "RunStarted": "run_started",
    "RunContent": "content_delta",
    "ToolCallStarted": "tool_call_started",
    "ToolCallCompleted": "tool_call_completed",
    "RunPaused": "run_paused",
    "RunUsage": "run_usage",
    "RunCompleted": "run_completed",
    "RunError": "run_error",
    "ArtifactEvent": "artifact_changed",
}

_DROPPED_LEGACY_EVENT_NAMES = frozenset(
    {
        "RunIntermediateContent",
        "RunContinued",
        "RunCancelled",
        "ReasoningStarted",
        "ReasoningStep",
        "ReasoningCompleted",
        "CustomEvent",
    }
)


def _normalize_payload(data: dict[str, Any]) -> dict[str, Any] | None:
    event_type = data.get("eventType")
    if not isinstance(event_type, str):
        return None
    if event_type in _DROPPED_LEGACY_EVENT_NAMES:
        return None
    mapped = LEGACY_RUN_EVENT_NAMES.get(event_type)
    normalized = {**data, "eventType": mapped or event_type}
    if normalized["eventType"] == "content_delta":
        normalized.pop("eventData", None)
    elif normalized["eventType"] == "run_completed":
        event_data = normalized.get("eventData")
        if isinstance(event_data, dict):
            cleaned = {k: v for k, v in event_data.items() if k != "contentType"}
            if cleaned:
                normalized["eventData"] = cleaned
            else:
                normalized.pop("eventData", None)
    elif normalized["eventType"] == "run_paused":
        event_data = normalized.get("eventData")
        if isinstance(event_data, dict):
            normalized["eventData"] = {
                k: v for k, v in event_data.items() if k not in ("model", "activeRequirements")
            }
    return normalized


def parse_run_event_json(payload: str) -> SimpleRunEvent | None:
    """Validate one persisted run-event JSON line (legacy or current names)."""
    try:
        data = json.loads(payload)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    normalized = _normalize_payload(data)
    if normalized is None:
        return None
    try:
        return SimpleRunEvent.model_validate(normalized)
    except Exception:
        return None
