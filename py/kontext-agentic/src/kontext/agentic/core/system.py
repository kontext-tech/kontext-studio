"""Runtime stream options."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kontext.schema import ToolCall

__all__ = ["StreamOptions"]


@dataclass(frozen=True)
class StreamOptions:
    """Options for streaming an agent run.

    ``tool_outputs`` + ``run_id`` resume a paused run whose required tools were
    executed externally (HITL). ``emit_tool_call_events`` is the client-visibility
    policy for tool-call events.
    """

    tool_outputs: Sequence[ToolCall] | None = None
    run_id: str | None = None
    emit_tool_call_events: bool = True
