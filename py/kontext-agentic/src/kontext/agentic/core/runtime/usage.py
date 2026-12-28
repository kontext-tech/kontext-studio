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


def _as_int(value: object) -> int:
    if isinstance(value, int):
        return value
    return 0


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

    def add(self, usage: ModelUsage, *, track_context: bool = True) -> RunTokenUsage:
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
            if track_context:
                self.last_context_tokens = usage.input_tokens + usage.output_tokens
        return call_token_usage(usage)

    def to_dict(self) -> dict[str, object]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "cache_write_tokens": self.cache_write_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "cost": self.cost,
            "last_context_tokens": self.last_context_tokens,
            "saw_usage": self.saw_usage,
        }

    @classmethod
    def from_dict(cls, data: object) -> UsageAccumulator:
        if not isinstance(data, dict):
            return cls()
        cost = data.get("cost")
        last_context = data.get("last_context_tokens")
        return cls(
            input_tokens=_as_int(data.get("input_tokens")),
            output_tokens=_as_int(data.get("output_tokens")),
            total_tokens=_as_int(data.get("total_tokens")),
            cache_read_tokens=_as_int(data.get("cache_read_tokens")),
            cache_write_tokens=_as_int(data.get("cache_write_tokens")),
            reasoning_tokens=_as_int(data.get("reasoning_tokens")),
            cost=float(cost) if isinstance(cost, (int, float)) else None,
            last_context_tokens=_as_int(last_context) if isinstance(last_context, int) else None,
            saw_usage=bool(data.get("saw_usage", False)),
        )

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
