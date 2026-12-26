"""Recovering token usage from persisted Agno session state."""

from __future__ import annotations

import json
from typing import Any

import pytest

from kontext.agent.harness import SessionUsageSnapshot
from kontext.harness.agno.usage import usage_snapshot_from_harness_state


def _blob(runs: list[Any]) -> str:
    return json.dumps({"runs": runs})


def test_recovers_last_turn_and_context_tokens() -> None:
    blob = _blob(
        [
            {
                "metrics": {"input_tokens": 500, "output_tokens": 100},
                "messages": [
                    {
                        "role": "assistant",
                        "metrics": {"input_tokens": 400, "output_tokens": 100},
                    }
                ],
            },
            {
                "metrics": {"input_tokens": 14372, "output_tokens": 1999},
                "messages": [
                    {"role": "user"},
                    {
                        "role": "assistant",
                        "metrics": {"input_tokens": 2798, "output_tokens": 653},
                    },
                    {
                        "role": "assistant",
                        "metrics": {"input_tokens": 6551, "output_tokens": 699},
                    },
                ],
            },
        ]
    )

    snapshot = usage_snapshot_from_harness_state(blob)

    assert snapshot == SessionUsageSnapshot(
        last_turn_input_tokens=14372,
        last_turn_output_tokens=1999,
        context_tokens=7250,
    )


def test_skips_trailing_runs_without_provider_usage() -> None:
    blob = _blob(
        [
            {
                "metrics": {"input_tokens": 900, "output_tokens": 100},
                "messages": [
                    {
                        "role": "assistant",
                        "metrics": {"input_tokens": 800, "output_tokens": 100},
                    }
                ],
            },
            {"metrics": {"input_tokens": 0, "output_tokens": 0}, "messages": []},
            {
                "messages": [
                    {"role": "assistant", "metrics": {"input_tokens": 0, "output_tokens": 0}}
                ]
            },
        ]
    )

    snapshot = usage_snapshot_from_harness_state(blob)

    assert snapshot == SessionUsageSnapshot(
        last_turn_input_tokens=900,
        last_turn_output_tokens=100,
        context_tokens=900,
    )


def test_uses_root_run_when_team_member_runs_are_present() -> None:
    blob = _blob(
        [
            {
                "team_id": "team-1",
                "created_at": 100,
                "metrics": {"input_tokens": 14372, "output_tokens": 1999},
                "messages": [
                    {
                        "role": "assistant",
                        "metrics": {"input_tokens": 6551, "output_tokens": 699},
                    }
                ],
            },
            {
                "agent_id": "sql-agent",
                "parent_run_id": "root-run",
                "created_at": 200,
                "metrics": {"input_tokens": 68478, "output_tokens": 6916},
                "messages": [
                    {
                        "role": "assistant",
                        "metrics": {"input_tokens": 13449, "output_tokens": 658},
                    }
                ],
            },
        ]
    )

    snapshot = usage_snapshot_from_harness_state(blob)

    assert snapshot == SessionUsageSnapshot(
        last_turn_input_tokens=14372,
        last_turn_output_tokens=1999,
        context_tokens=7250,
    )


def test_returns_none_without_usable_runs() -> None:
    assert usage_snapshot_from_harness_state(None) is None
    assert usage_snapshot_from_harness_state("") is None
    assert usage_snapshot_from_harness_state("not json") is None
    assert usage_snapshot_from_harness_state("[]") is None
    assert usage_snapshot_from_harness_state("{}") is None
    assert usage_snapshot_from_harness_state(_blob([])) is None
    assert usage_snapshot_from_harness_state(_blob(["unexpected"])) is None


@pytest.mark.parametrize(
    "message",
    [
        {"role": "assistant", "metrics": None},
        {"role": "assistant", "metrics": {"input_tokens": 0, "output_tokens": 50}},
        {"role": "user", "metrics": {"input_tokens": 500, "output_tokens": 50}},
    ],
)
def test_context_ignores_messages_without_input_usage(message: dict[str, Any]) -> None:
    blob = _blob(
        [
            {
                "metrics": {"input_tokens": 600, "output_tokens": 80},
                "messages": [message],
            }
        ]
    )

    snapshot = usage_snapshot_from_harness_state(blob)

    assert snapshot == SessionUsageSnapshot(
        last_turn_input_tokens=600,
        last_turn_output_tokens=80,
        context_tokens=None,
    )
