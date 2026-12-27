"""Recovering token usage from Agno runs and persisted harness state.

Live runs report usage through the neutral ``RunTokenUsage`` event payload.
This module maps Agno metric objects to that payload and recovers the same
numbers from the opaque harness-state blob (the Agno session row) for sessions
recorded before those fields were persisted.
"""

from __future__ import annotations

import json
from typing import Any

from kontext.agent.harness import SessionUsageSnapshot
from kontext.schema import RunTokenUsage


def _as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def context_tokens_from_messages(messages: Any) -> int | None:
    """Tokens occupying the model context window after the latest assistant reply.

    The prompt of the last assistant reply is what the next turn replays from
    history; adding that reply's own output gives the context size after the
    turn. Returns ``None`` when no message carries provider-reported usage.
    """
    if not messages:
        return None
    for message in reversed(list(messages)):
        if getattr(message, "role", None) != "assistant":
            continue
        metrics = getattr(message, "metrics", None)
        if metrics is None:
            continue
        input_tokens = _as_int(getattr(metrics, "input_tokens", 0))
        if input_tokens <= 0:
            continue
        output_tokens = _as_int(getattr(metrics, "output_tokens", 0))
        return input_tokens + output_tokens
    return None


def run_token_usage_from_metrics(
    metrics: Any,
    *,
    messages: Any = None,
) -> RunTokenUsage | None:
    """Map Agno's per-run metrics to the wire token-usage payload.

    Providers that do not report usage leave the metric counters at zero;
    treat that as unavailable instead of emitting a zero usage block.
    """
    if metrics is None:
        return None

    input_tokens = _as_int(getattr(metrics, "input_tokens", 0))
    output_tokens = _as_int(getattr(metrics, "output_tokens", 0))
    if input_tokens == 0 and output_tokens == 0:
        return None

    total_tokens = _as_int(getattr(metrics, "total_tokens", 0))
    cache_read_tokens = _as_int(getattr(metrics, "cache_read_tokens", 0))
    cache_write_tokens = _as_int(getattr(metrics, "cache_write_tokens", 0))
    reasoning_tokens = _as_int(getattr(metrics, "reasoning_tokens", 0))
    cost = getattr(metrics, "cost", None)

    return RunTokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens or input_tokens + output_tokens,
        cache_read_tokens=cache_read_tokens or None,
        cache_write_tokens=cache_write_tokens or None,
        reasoning_tokens=reasoning_tokens or None,
        context_tokens=context_tokens_from_messages(messages) if messages is not None else None,
        cost=cost,
    )


def _root_runs_latest_first(runs: list[Any]) -> list[dict[str, Any]]:
    """Top-level runs (coordinator or single agent) ordered newest first.

    Delegated member runs carry ``parent_run_id`` and report their own model
    calls and context; the session's context window belongs to the root run only.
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


def _snapshot_from_runs(runs: list[Any]) -> SessionUsageSnapshot | None:
    last_turn: tuple[int, int] | None = None
    context_tokens: int | None = None

    for run in _root_runs_latest_first(runs):
        if last_turn is None:
            metrics = run.get("metrics")
            if isinstance(metrics, dict):
                input_tokens = _as_int(metrics.get("input_tokens"))
                output_tokens = _as_int(metrics.get("output_tokens"))
                if input_tokens or output_tokens:
                    last_turn = (input_tokens, output_tokens)

        if context_tokens is None:
            messages = run.get("messages")
            if isinstance(messages, list):
                for message in reversed(messages):
                    if not isinstance(message, dict) or message.get("role") != "assistant":
                        continue
                    metrics = message.get("metrics")
                    if not isinstance(metrics, dict):
                        continue
                    input_tokens = _as_int(metrics.get("input_tokens"))
                    if input_tokens <= 0:
                        continue
                    context_tokens = input_tokens + _as_int(metrics.get("output_tokens"))
                    break

        if last_turn is not None and context_tokens is not None:
            break

    if last_turn is None and context_tokens is None:
        return None
    return SessionUsageSnapshot(
        last_turn_input_tokens=last_turn[0] if last_turn is not None else None,
        last_turn_output_tokens=last_turn[1] if last_turn is not None else None,
        context_tokens=context_tokens,
    )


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

    return _snapshot_from_runs(runs)
