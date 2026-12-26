"""Recovering token usage from persisted Agno harness state.

Live runs report usage through the neutral ``RunTokenUsage`` event payload.
This module recovers the same numbers from the opaque harness-state blob (the
Agno session row) for sessions recorded before those fields were persisted.
"""

from __future__ import annotations

import json
from typing import Any

from kontext.agent.harness import SessionUsageSnapshot


def _as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _root_runs_latest_first(runs: list[Any]) -> list[dict[str, Any]]:
    """Top-level runs (coordinator or single agent) ordered newest first.

    Team member runs carry ``parent_run_id`` and report their own model calls
    and context; the session's context window belongs to the root run only.
    """
    dict_runs = [run for run in runs if isinstance(run, dict)]
    root_runs = [run for run in dict_runs if not run.get("parent_run_id")] or dict_runs
    indexed = list(enumerate(root_runs))

    def _recency(item: tuple[int, dict[str, Any]]) -> tuple[float, int]:
        index, run = item
        created_at = run.get("created_at")
        timestamp = float(created_at) if isinstance(created_at, (int, float)) else float("-inf")
        return timestamp, index

    return [run for _, run in sorted(indexed, key=_recency, reverse=True)]


def _last_turn_usage(runs: list[Any]) -> tuple[int, int] | None:
    for run in _root_runs_latest_first(runs):
        metrics = run.get("metrics")
        if not isinstance(metrics, dict):
            continue
        input_tokens = _as_int(metrics.get("input_tokens"))
        output_tokens = _as_int(metrics.get("output_tokens"))
        if input_tokens or output_tokens:
            return input_tokens, output_tokens
    return None


def _context_tokens(runs: list[Any]) -> int | None:
    for run in _root_runs_latest_first(runs):
        messages = run.get("messages")
        if not isinstance(messages, list):
            continue
        for message in reversed(messages):
            if not isinstance(message, dict) or message.get("role") != "assistant":
                continue
            metrics = message.get("metrics")
            if not isinstance(metrics, dict):
                continue
            input_tokens = _as_int(metrics.get("input_tokens"))
            if input_tokens <= 0:
                continue
            return input_tokens + _as_int(metrics.get("output_tokens"))
    return None


def usage_snapshot_from_harness_state(state_json: str | None) -> SessionUsageSnapshot | None:
    """Extract latest-turn and context token counts from a persisted Agno session blob."""
    if not state_json:
        return None
    try:
        data = json.loads(state_json)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    runs = data.get("runs")
    if not isinstance(runs, list) or not runs:
        return None

    last_turn = _last_turn_usage(runs)
    context_tokens = _context_tokens(runs)
    if last_turn is None and context_tokens is None:
        return None
    return SessionUsageSnapshot(
        last_turn_input_tokens=last_turn[0] if last_turn is not None else None,
        last_turn_output_tokens=last_turn[1] if last_turn is not None else None,
        context_tokens=context_tokens,
    )
