"""Versioned runtime session-state document.

The runtime owns this JSON document. ``SessionPersistence`` stores it opaquely
(the state row is renamed to ``agent_runtime_states`` in the composition-switch
commit). Payloads that cannot be parsed or carry an older schema version are
treated as absent state — old Agno blobs are intentionally not migrated.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from kontext.common.contracts import (
    ModelContentPart,
    ModelMessage,
    ReasoningPart,
    TextPart,
    ToolCallPart,
    ToolResultPart,
)

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1

__all__ = [
    "SCHEMA_VERSION",
    "RuntimeState",
    "StateMessage",
    "UsageSnapshot",
    "deserialize_messages",
    "new_message_id",
    "serialize_messages",
    "state_message_from_parts",
]


def new_message_id() -> str:
    return uuid4().hex


@dataclass(frozen=True)
class StateMessage:
    """One canonical conversation message with a stable id for snapshots."""

    id: str
    message: ModelMessage


def state_message_from_parts(
    role: Any,
    parts: tuple[ModelContentPart, ...] = (),
    *,
    provider_state: dict[str, Any] | None = None,
    message_id: str | None = None,
) -> StateMessage:
    return StateMessage(
        id=message_id or new_message_id(),
        message=ModelMessage(role=role, parts=parts, provider_state=provider_state),
    )


def _serialize_part(part: ModelContentPart) -> dict[str, Any]:
    if isinstance(part, TextPart):
        return {"type": "text", "text": part.text}
    if isinstance(part, ReasoningPart):
        return {"type": "reasoning", "text": part.text}
    if isinstance(part, ToolCallPart):
        return {
            "type": "tool_call",
            "tool_call_id": part.tool_call_id,
            "tool_name": part.tool_name,
            "arguments": part.arguments,
        }
    if isinstance(part, ToolResultPart):
        return {
            "type": "tool_result",
            "tool_call_id": part.tool_call_id,
            "tool_name": part.tool_name,
            "content": part.content,
            "is_error": part.is_error,
        }
    return {"type": "unknown"}


def _deserialize_part(data: Any) -> ModelContentPart | None:
    if not isinstance(data, dict):
        return None
    part_type = data.get("type")
    if part_type == "text":
        return TextPart(text=str(data.get("text") or ""))
    if part_type == "reasoning":
        return ReasoningPart(text=str(data.get("text") or ""))
    if part_type == "tool_call":
        arguments = data.get("arguments")
        return ToolCallPart(
            tool_call_id=str(data.get("tool_call_id") or ""),
            tool_name=str(data.get("tool_name") or ""),
            arguments=dict(arguments) if isinstance(arguments, dict) else {},
        )
    if part_type == "tool_result":
        return ToolResultPart(
            tool_call_id=str(data.get("tool_call_id") or ""),
            tool_name=str(data.get("tool_name") or ""),
            content=str(data.get("content") or ""),
            is_error=bool(data.get("is_error", False)),
        )
    return None


def serialize_messages(messages: list[StateMessage]) -> list[dict[str, Any]]:
    serialized: list[dict[str, Any]] = []
    for state_message in messages:
        message = state_message.message
        serialized.append(
            {
                "id": state_message.id,
                "role": message.role,
                "parts": [_serialize_part(part) for part in message.parts],
                "provider_state": message.provider_state,
            }
        )
    return serialized


def deserialize_messages(raw: Any) -> list[StateMessage]:
    messages: list[StateMessage] = []
    if not isinstance(raw, list):
        return messages
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        role = entry.get("role")
        if role not in ("user", "assistant", "tool"):
            continue
        parts = tuple(
            part
            for item in (entry.get("parts") or [])
            if (part := _deserialize_part(item)) is not None
        )
        provider_state = entry.get("provider_state")
        messages.append(
            StateMessage(
                id=str(entry.get("id") or new_message_id()),
                message=ModelMessage(
                    role=role,
                    parts=parts,
                    provider_state=provider_state if isinstance(provider_state, dict) else None,
                ),
            )
        )
    return messages


@dataclass
class UsageSnapshot:
    last_turn_input_tokens: int | None = None
    last_turn_output_tokens: int | None = None
    context_tokens: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "last_turn_input_tokens": self.last_turn_input_tokens,
            "last_turn_output_tokens": self.last_turn_output_tokens,
            "context_tokens": self.context_tokens,
        }

    @classmethod
    def from_dict(cls, data: Any) -> UsageSnapshot:
        if not isinstance(data, dict):
            return cls()
        return cls(
            last_turn_input_tokens=_as_optional_int(data.get("last_turn_input_tokens")),
            last_turn_output_tokens=_as_optional_int(data.get("last_turn_output_tokens")),
            context_tokens=_as_optional_int(data.get("context_tokens")),
        )


def _as_optional_int(value: Any) -> int | None:
    return value if isinstance(value, int) else None


@dataclass
class RuntimeState:
    """The runtime's own per-session state document."""

    messages: list[StateMessage] = field(default_factory=list)
    pause: dict[str, Any] | None = None
    # delegation tool_call_id -> serialized SubAgentTrace record
    traces: dict[str, dict[str, Any]] = field(default_factory=dict)
    session_state: dict[str, Any] = field(default_factory=dict)
    usage: UsageSnapshot = field(default_factory=UsageSnapshot)
    compaction: dict[str, Any] | None = None
    rolling_summary: dict[str, Any] | None = None

    def to_json(self) -> str:
        return json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "messages": serialize_messages(self.messages),
                "pause": self.pause,
                "traces": self.traces,
                "session_state": self.session_state,
                "usage": self.usage.to_dict(),
                "compaction": self.compaction,
                "rolling_summary": self.rolling_summary,
            },
            ensure_ascii=True,
        )

    @classmethod
    def from_json(cls, raw: str | None) -> RuntimeState | None:
        if not raw:
            return None
        try:
            data = json.loads(raw)
        except Exception:
            logger.warning("Ignoring unparseable runtime state document")
            return None
        if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
            return None
        pause = data.get("pause")
        traces = data.get("traces")
        session_state = data.get("session_state")
        compaction = data.get("compaction")
        rolling_summary = data.get("rolling_summary")
        return cls(
            messages=deserialize_messages(data.get("messages")),
            pause=pause if isinstance(pause, dict) else None,
            traces=dict(traces) if isinstance(traces, dict) else {},
            session_state=dict(session_state) if isinstance(session_state, dict) else {},
            usage=UsageSnapshot.from_dict(data.get("usage")),
            compaction=compaction if isinstance(compaction, dict) else None,
            rolling_summary=rolling_summary if isinstance(rolling_summary, dict) else None,
        )
