"""Unit tests for pure runtime guard helpers."""

from __future__ import annotations

from kontext.agentic.core.runtime.loop_detection import LoopDetector


def test_loop_detector_warns_then_stops_on_identical_calls() -> None:
    detector = LoopDetector()

    verdicts = [detector.observe("list_notebooks", {"page": 1}).verdict for _ in range(5)]
    assert verdicts == ["ok", "ok", "warn", "warn", "stop"]

    other = detector.observe("list_notebooks", {"page": 2})
    assert other.verdict == "ok"
