"""Neutral streaming buffering for run events.

``EventBuffer`` merges small ``content_delta`` chunks at markdown-safe line
boundaries before they reach the client. It never drops a non-buffered event
and flushes buffered content when the stream switches between text and
reasoning so ordering is preserved.
"""

from __future__ import annotations

from dataclasses import dataclass

from kontext.schema import RunEvent, SimpleRunEvent

__all__ = ["EventBuffer"]


@dataclass
class EventBuffer:
    """Buffer for optimizing ``content_delta`` streaming."""

    max_buffer_size: int = 512  # Characters to buffer before flushing
    enabled: bool = True

    _buffered_content: str = ""
    _buffered_reasoning: str = ""

    def should_buffer(self, event: SimpleRunEvent) -> bool:
        """Check if event should be buffered."""
        if not self.enabled:
            return False
        if event.event_type != RunEvent.CONTENTDELTA:
            return False
        return event.content is not None or bool(event.reasoning)

    def add_event(self, event: SimpleRunEvent) -> list[SimpleRunEvent]:
        """Add an event; return buffered/flushed events in stream order."""
        if not self.should_buffer(event):
            emitted: list[SimpleRunEvent] = []
            flushed = self.flush()
            if flushed is not None:
                emitted.append(flushed)
            emitted.append(event)
            return emitted

        emitted = []
        if (event.content and self._buffered_reasoning and not self._buffered_content) or (
            event.reasoning and self._buffered_content and not self._buffered_reasoning
        ):
            flushed = self.flush()
            if flushed is not None:
                emitted.append(flushed)

        if event.content:
            self._buffered_content += event.content
        if event.reasoning:
            self._buffered_reasoning += event.reasoning

        total_buffered = len(self._buffered_content) + len(self._buffered_reasoning)
        if total_buffered >= self.max_buffer_size:
            # Only flush at a newline boundary to avoid breaking markdown tables,
            # unless the buffer is significantly over limit (prevent unbounded growth).
            last_char_content = self._buffered_content[-1] if self._buffered_content else ""
            last_char_reasoning = self._buffered_reasoning[-1] if self._buffered_reasoning else ""
            if (
                last_char_content == "\n"
                or last_char_reasoning == "\n"
                or total_buffered >= self.max_buffer_size * 2
            ):
                flushed = self.flush()
                if flushed is not None:
                    emitted.append(flushed)
        return emitted

    def flush(self) -> SimpleRunEvent | None:
        """Flush buffered content and return a consolidated event."""
        if not self._buffered_content and not self._buffered_reasoning:
            return None

        consolidated_event = SimpleRunEvent(
            event_type=RunEvent.CONTENTDELTA,
            content=self._buffered_content if self._buffered_content else None,
            reasoning=self._buffered_reasoning if self._buffered_reasoning else None,
        )
        self._buffered_content = ""
        self._buffered_reasoning = ""
        return consolidated_event
