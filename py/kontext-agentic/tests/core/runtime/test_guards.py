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


def test_silent_truncation_requires_provider_usage_and_large_prompt() -> None:
    assert is_silently_truncated(estimated_prompt_tokens=2000, reported_input_tokens=None) is False
    assert is_silently_truncated(estimated_prompt_tokens=100, reported_input_tokens=10) is False
    assert is_silently_truncated(estimated_prompt_tokens=2000, reported_input_tokens=1500) is False
    assert is_silently_truncated(estimated_prompt_tokens=2000, reported_input_tokens=400)
