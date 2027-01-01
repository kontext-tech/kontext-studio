"""Cheap local token estimates for context-size safety checks."""

from __future__ import annotations

import json
import math

from kontext.common.contracts import (
    ModelMessage,
    ModelRequest,
    ReasoningPart,
    TextPart,
    ToolCallPart,
    ToolResultPart,
)

CHARS_PER_TOKEN = 3
MIN_TRUNCATION_ESTIMATE = 512
SILENT_TRUNCATION_RATIO = 0.5


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / CHARS_PER_TOKEN))


def _estimate_part_tokens(part: object) -> int:
    if isinstance(part, (TextPart, ReasoningPart)):
        return estimate_tokens(part.text)
    if isinstance(part, ToolCallPart):
        arguments = json.dumps(
            part.arguments, ensure_ascii=True, default=str, separators=(",", ":")
        )
        return estimate_tokens(part.tool_name) + estimate_tokens(arguments)
    if isinstance(part, ToolResultPart):
        return estimate_tokens(part.tool_name) + estimate_tokens(part.content)
    return 0


def _estimate_message_tokens(message: ModelMessage) -> int:
    return 4 + sum(_estimate_part_tokens(part) for part in message.parts)


def estimate_request_tokens(request: ModelRequest) -> int:
    """Over-estimate the prompt size of one model request."""
    total = estimate_tokens(request.system or "")
    total += sum(_estimate_message_tokens(message) for message in request.messages)
    if request.tools:
        tool_payload = [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            }
            for tool in request.tools
        ]
        total += estimate_tokens(json.dumps(tool_payload, ensure_ascii=True, separators=(",", ":")))
    return total + 8


def is_silently_truncated(
    *, estimated_prompt_tokens: int, reported_input_tokens: int | None
) -> bool:
    """True when the provider reports far fewer prompt tokens than we sent.

    Local servers such as LM Studio and Ollama clip the prompt to their loaded
    context size instead of raising an overflow error; a materially smaller
    prompt token count is the only signal that truncation occurred.
    """
    if not reported_input_tokens or reported_input_tokens <= 0:
        return False
    if estimated_prompt_tokens < MIN_TRUNCATION_ESTIMATE:
        return False
    return reported_input_tokens < estimated_prompt_tokens * SILENT_TRUNCATION_RATIO


__all__ = [
    "CHARS_PER_TOKEN",
    "MIN_TRUNCATION_ESTIMATE",
    "SILENT_TRUNCATION_RATIO",
    "estimate_request_tokens",
    "estimate_tokens",
    "is_silently_truncated",
]
