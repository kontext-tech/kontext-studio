"""Framework-neutral toolkit primitives and tool metadata."""

from __future__ import annotations

from collections.abc import Callable, Sequence

ToolCallable = Callable[..., object]


class FrameworkToolkit:
    """Toolkit container exposing canonical tool callables."""

    def __init__(
        self,
        *,
        name: str,
        tools: Sequence[ToolCallable] | None = None,
    ) -> None:
        self.name = name
        self._tools = list(tools or [])

    def get_tool_callables(self) -> list[ToolCallable]:
        """Return the tool callables exposed by this toolkit."""
        return list(self._tools)
