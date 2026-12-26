"""Agent runtime behaviour configuration.

This is deliberately **not** a wire model. It carries the per-run knobs that
shape how an agent behaves (history, summarisation, tool budgets), while model
identity lives in the resolved :class:`~kontext.common.contracts.ResolvedModelConfig`
binding. Keeping the two apart stops a behaviour config from becoming a second
source of truth for which model to call.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from kontext.schema import ModelReasoningEffort


class CompactionSettings(BaseModel):
    """Harness-neutral conversation compaction policy.

    When a conversation approaches the model's context window, harnesses that
    support compaction replace older turns in the replayed context with a
    generated summary (the stored conversation is left untouched). Harnesses
    without compaction support ignore these knobs.

    - ``trigger_ratio`` is the fraction of the model's context window at which
      compaction should kick in proactively.
    - ``retain_turns`` is the number of recent turns kept verbatim in front of
      the fold.
    - ``recover_on_overflow`` lets the harness fold and retry when the provider
      rejects an oversized request, which also covers models whose context
      window is unknown.

    When compaction is enabled, harnesses should prefer it over rolling session
    summaries (``AgentConfig.summary``) so the context carries only one summary
    of past turns.
    """

    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    trigger_ratio: float = Field(default=0.8, gt=0, le=1)
    retain_turns: int = Field(default=3, ge=0)
    recover_on_overflow: bool = True


class AgentConfig(BaseModel):
    """Harness-neutral behaviour knobs for an agent run."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True, validate_assignment=True)

    reasoning_effort: ModelReasoningEffort | None = None
    markdown: bool = True
    tool_call_limit: int | None = 50
    default_sample_limit: int = 3
    sql_dialect: str = "DuckDB"
    add_history_to_context: bool = True
    num_history_runs: int = 3
    max_tool_calls_from_history: int | None = 3
    telemetry: bool = False
    summary: bool = True
    debug_mode: bool = False
    compaction: CompactionSettings = Field(default_factory=CompactionSettings)


__all__ = ["AgentConfig", "CompactionSettings"]
