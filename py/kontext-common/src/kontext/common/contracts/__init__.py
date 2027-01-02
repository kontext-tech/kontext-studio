"""Shared runtime data contracts.

These are persisted or passed across package boundaries, but they are not wire
payloads (``kontext.schema``) and not ORM rows (``kontext.data.models``).
"""

from .agent_config import AgentConfig, CompactionSettings
from .model_messages import (
    ModelCompleted,
    ModelContentPart,
    ModelErrorKind,
    ModelFailed,
    ModelMessage,
    ModelMessageRole,
    ModelRequest,
    ModelStopReason,
    ModelStreamEvent,
    ModelToolSchema,
    ModelUsage,
    ReasoningDelta,
    ReasoningPart,
    TextDelta,
    TextPart,
    ToolCallCompleted,
    ToolCallPart,
    ToolResultPart,
)
from .model_runtime import ModelRuntime
from .resolved_model_config import ResolvedModelConfig

__all__ = [
    "AgentConfig",
    "CompactionSettings",
    "ModelCompleted",
    "ModelContentPart",
    "ModelErrorKind",
    "ModelFailed",
    "ModelMessage",
    "ModelMessageRole",
    "ModelRequest",
    "ModelRuntime",
    "ModelStopReason",
    "ModelStreamEvent",
    "ModelToolSchema",
    "ModelUsage",
    "ReasoningDelta",
    "ReasoningPart",
    "ResolvedModelConfig",
    "TextDelta",
    "TextPart",
    "ToolCallCompleted",
    "ToolCallPart",
    "ToolResultPart",
]
