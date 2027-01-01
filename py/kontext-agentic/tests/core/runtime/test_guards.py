"""Unit tests for pure runtime guard helpers."""

from __future__ import annotations

from kontext.agentic.core.runtime.loop_detection import LoopDetector
from kontext.agentic.core.runtime.tokens import estimate_request_tokens, is_silently_truncated
from kontext.common.contracts import ModelMessage, ModelRequest, TextPart


def test_loop_detector_warns_then_stops_on_identical_calls() -> None:
    detector = LoopDetector()

    verdicts = [detector.observe("list_notebooks", {"page": 1}).verdict for _ in range(5)]
    assert verdicts == ["ok", "ok", "warn", "warn", "stop"]

    other = detector.observe("list_notebooks", {"page": 2})
    assert other.verdict == "ok"


def test_estimate_request_tokens_includes_system_messages_and_tool_results() -> None:
    request = ModelRequest(
        system="s" * 300,
        messages=(ModelMessage(role="user", parts=(TextPart(text="u" * 600),)),),
    )

    assert estimate_request_tokens(request) >= 300


def test_silent_truncation_ignores_normal_estimator_overcount() -> None:
    # Observed on LM Studio gpt-oss-20b: a 131k-window model reported the real
    # prompt size as 4285 tokens while the schema-heavy estimate was 8698.
    assert (
        is_silently_truncated(
            estimated_prompt_tokens=8698,
            reported_input_tokens=4285,
            context_window=131072,
        )
        is False
    )


def test_silent_truncation_requires_provider_usage_and_large_prompt() -> None:
    assert is_silently_truncated(estimated_prompt_tokens=2000, reported_input_tokens=None) is False
    assert is_silently_truncated(estimated_prompt_tokens=100, reported_input_tokens=10) is False
    assert is_silently_truncated(estimated_prompt_tokens=2000, reported_input_tokens=1500) is False
    assert (
        is_silently_truncated(
            estimated_prompt_tokens=2000, reported_input_tokens=400, context_window=131072
        )
        is True
    )


def test_silent_truncation_flags_prompt_at_known_window() -> None:
    assert (
        is_silently_truncated(
            estimated_prompt_tokens=6000,
            reported_input_tokens=4000,
            context_window=4096,
        )
        is True
    )
    assert (
        is_silently_truncated(
            estimated_prompt_tokens=4500,
            reported_input_tokens=4000,
            context_window=4096,
        )
        is False
    )
