"""Model-client request and stream-event DTOs.

These are in-process contracts between the agent runtime (``kontext.agentic.core``)
and the provider clients (``kontext-llm``). They are not wire payloads: the
runtime maps them to ``SimpleRunEvent``/``RunEvent`` at the boundary.

Provider differences live in the concrete ``ModelClientProtocol`` implementations:

- an assistant turn may carry several tool calls;
- provider-native continuation data (Anthropic thinking blocks with
  signatures, Gemini parts with thought signatures) round-trips through
  ``ModelMessage.provider_state`` verbatim — the runtime persists it without
  interpreting it;
- provider failures are reported as a final ``ModelFailed`` stream event
  instead of raising, with a distinguishable ``context_overflow`` kind for
  compaction recovery.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from kontext.schema import ModelReasoningEffort

ModelMessageRole = Literal["user", "assistant", "tool"]
ModelStopReason = Literal["stop", "tool_calls", "length", "content_filter", "error"]
ModelErrorKind = Literal[
    "authentication",
    "context_overflow",
    "invalid_request",
    "rate_limit",
    "transient",
    "unknown",
]


@dataclass(frozen=True, slots=True)
class TextPart:
    """Assistant/user visible text."""

    text: str


@dataclass(frozen=True, slots=True)
class ReasoningPart:
    """Model reasoning text for display and history snapshots.

    Providers that require their own reasoning blocks on replay keep them in
    the assistant message's opaque ``provider_state``; this part is not enough
    on its own for those providers.
    """

    text: str


@dataclass(frozen=True, slots=True)
class ToolCallPart:
    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolResultPart:
    """One tool result returned to the model, keyed by tool call id."""

    tool_call_id: str
    tool_name: str
    content: str
    is_error: bool = False


ModelContentPart = TextPart | ReasoningPart | ToolCallPart | ToolResultPart


@dataclass(frozen=True, slots=True)
class ModelMessage:
    """One neutral conversation message."""

    role: ModelMessageRole
    parts: tuple[ModelContentPart, ...] = ()
    # Opaque client-owned continuation data for assistant turns. Must be
    # JSON-serializable because the runtime persists it in session state.
    provider_state: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class ModelToolSchema:
    """Model-facing tool definition (JSON schema parameters)."""

    name: str
    description: str
    parameters: dict[str, Any]
    strict: bool = False


@dataclass(frozen=True, slots=True)
class ModelRequest:
    """One model call: system prompt, conversation and tool surface."""

    messages: tuple[ModelMessage, ...]
    system: str | None = None
    tools: tuple[ModelToolSchema, ...] = ()
    max_tokens: int | None = None
    reasoning_effort: ModelReasoningEffort | None = None


@dataclass(frozen=True, slots=True)
class TextDelta:
    text: str


@dataclass(frozen=True, slots=True)
class ReasoningDelta:
    text: str


@dataclass(frozen=True, slots=True)
class ToolCallCompleted:
    """A fully assembled tool call emitted by a streamed model turn."""

    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ModelUsage:
    """Token usage for one completed model call, provider-normalized."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int | None = None
    cache_read_tokens: int | None = None
    cache_write_tokens: int | None = None
    reasoning_tokens: int | None = None
    cost: float | None = None


@dataclass(frozen=True, slots=True)
class ModelCompleted:
    """Terminal success event for one model call."""

    stop_reason: ModelStopReason = "stop"
    # Provider-native continuation for the assistant turn (e.g. Anthropic
    # content blocks with thinking signatures). JSON-serializable.
    provider_state: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class ModelFailed:
    """Terminal failure event for one model call."""

    message: str
    kind: ModelErrorKind = "unknown"


ModelStreamEvent = (
    TextDelta | ReasoningDelta | ToolCallCompleted | ModelUsage | ModelCompleted | ModelFailed
)

__all__ = [
    "ModelCompleted",
    "ModelContentPart",
    "ModelErrorKind",
    "ModelFailed",
    "ModelMessage",
    "ModelMessageRole",
    "ModelRequest",
    "ModelStopReason",
    "ModelStreamEvent",
    "ModelToolSchema",
    "ModelUsage",
    "ReasoningDelta",
    "ReasoningPart",
    "TextDelta",
    "TextPart",
    "ToolCallCompleted",
    "ToolCallPart",
    "ToolResultPart",
]
