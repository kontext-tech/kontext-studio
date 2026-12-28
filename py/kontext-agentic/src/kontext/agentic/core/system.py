"""Runtime stream options."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kontext.schema import ToolCall

__all__ = ["StreamOptions"]


@dataclass(frozen=True)
class StreamOptions:
    """Options for streaming an agent run.

    ``tool_outputs`` resume a paused run whose required tools were executed
    externally (HITL); ``run_id`` optionally identifies the paused run so stale
    outputs cannot resume a different pause. ``emit_tool_call_events`` is the
    client-visibility policy for tool-call events.
    """

    tool_outputs: Sequence[ToolCall] | None = None
    run_id: str | None = None
    emit_tool_call_events: bool = True
