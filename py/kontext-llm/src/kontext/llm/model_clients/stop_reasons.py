"""Shared stop-reason normalization for model-client stream translators."""

from __future__ import annotations

from collections.abc import Callable

from kontext.common.contracts import ModelStopReason


def map_stop_reason(
    raw: str | None,
    *,
    has_tool_calls: bool,
    mapping: dict[str, ModelStopReason],
    normalize: Callable[[str], str] = str,
) -> ModelStopReason:
    if raw is None:
        return "tool_calls" if has_tool_calls else "stop"
    mapped = mapping.get(normalize(raw), "stop")
    if has_tool_calls and mapped == "stop":
        return "tool_calls"
    return mapped
