"""Token-usage normalization for the in-repo agent runtime.

Provider clients report ``ModelUsage`` per model call; the runtime aggregates
one run's calls into the wire ``RunTokenUsage`` payload and derives context
occupancy from the last root call (``input + output``).
"""

from __future__ import annotations

from dataclasses import dataclass

from kontext.common.contracts import ModelUsage
from kontext.schema import RunTokenUsage

__all__ = ["UsageAccumulator", "call_token_usage"]


def _call_total(usage: ModelUsage) -> int:
    return usage.total_tokens or usage.input_tokens + usage.output_tokens


def call_token_usage(usage: ModelUsage) -> RunTokenUsage:
    """Map one model call's usage to the wire payload."""
    return RunTokenUsage(
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        total_tokens=_call_total(usage),
        cache_read_tokens=usage.cache_read_tokens or None,
        cache_write_tokens=usage.cache_write_tokens or None,
        reasoning_tokens=usage.reasoning_tokens or None,
        cost=usage.cost,
    )


@dataclass
class UsageAccumulator:
    """Aggregate usage across model calls of one run."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0
    cost: float | None = None
    last_context_tokens: int | None = None
    saw_usage: bool = False

    def add(self, usage: ModelUsage) -> RunTokenUsage:
        """Record one call and return its per-call wire usage payload."""
        if usage.input_tokens or usage.output_tokens:
            self.saw_usage = True
            self.input_tokens += usage.input_tokens
            self.output_tokens += usage.output_tokens
            self.total_tokens += _call_total(usage)
            self.cache_read_tokens += usage.cache_read_tokens or 0
            self.cache_write_tokens += usage.cache_write_tokens or 0
            self.reasoning_tokens += usage.reasoning_tokens or 0
            if usage.cost is not None:
                self.cost = (self.cost or 0.0) + usage.cost
            self.last_context_tokens = usage.input_tokens + usage.output_tokens
        return call_token_usage(usage)

    def aggregated(self) -> RunTokenUsage | None:
        """Run-level usage payload (context tokens attached when known)."""
        if not self.saw_usage:
            return None
        return RunTokenUsage(
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            total_tokens=self.total_tokens or self.input_tokens + self.output_tokens,
            cache_read_tokens=self.cache_read_tokens or None,
            cache_write_tokens=self.cache_write_tokens or None,
            reasoning_tokens=self.reasoning_tokens or None,
            context_tokens=self.last_context_tokens,
            cost=self.cost,
        )
