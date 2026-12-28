"""Shared settings and helpers for provider model clients."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from kontext.common.contracts import ResolvedModelConfig
from kontext.schema import ModelReasoningEffort


@dataclass(frozen=True, slots=True)
class ModelClientSettings:
    """Resolved transport and identity for one model client instance."""

    adapter_type: str
    provider: str
    model_id: str
    base_url: str | None
    api_key: str | None
    reasoning_effort: ModelReasoningEffort | None
    default_max_tokens: int | None
    resolved_config: ResolvedModelConfig
    credentials: Mapping[str, str]


def parse_tool_arguments(raw: str) -> dict[str, Any]:
    """Parse streamed tool-call arguments; malformed JSON becomes empty args.

    The runtime validates required arguments and returns an error result to the
    model, the same path as a model omitting an argument.
    """
    if not raw.strip():
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def new_tool_call_id() -> str:
    """Synthesize a tool-call id for providers that omit one."""
    return f"call_{uuid4().hex}"


def field_of(obj: object, *names: str) -> object | None:
    """Read an SDK field, falling back to pydantic ``model_extra`` provider fields."""
    if obj is None:
        return None
    for name in names:
        value = getattr(obj, name, None)
        if value is not None:
            return value
    extra = getattr(obj, "model_extra", None)
    if isinstance(extra, dict):
        for name in names:
            value = extra.get(name)
            if value is not None:
                return value
    return None


def as_int(value: object) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return 0
    return 0


def as_sequence(value: object) -> tuple[object, ...]:
    """Return SDK list fields as a tuple, tolerating None or odd shapes."""
    if isinstance(value, (list, tuple)):
        return tuple(value)
    return ()


__all__ = [
    "ModelClientSettings",
    "as_int",
    "as_sequence",
    "field_of",
    "new_tool_call_id",
    "parse_tool_arguments",
]
