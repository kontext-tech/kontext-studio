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
# The local estimate deliberately over-counts and can exceed real tokenizers by
# ~2x on schema-heavy prompts, so a shortfall alone is only suspicious when it
# is severe. A prompt at the effective window with a larger estimate is also
# truncation evidence, but only when the window is known.
TRUNCATION_SHORTFALL_RATIO = 1 / 3
TRUNCATION_WINDOW_RATIO = 0.9
TRUNCATION_WINDOW_MARGIN = 1.25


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
    *,
    estimated_prompt_tokens: int,
    reported_input_tokens: int | None,
    context_window: int | None = None,
) -> bool:
    """Detect a provider that clipped the prompt instead of raising an error.

    Local servers such as LM Studio and Ollama clip to their loaded context
    size. Because the local estimate is intentionally conservative and can be
    more than 2x a dense tokenizer's count, weak shortfalls are ignored. We
    flag either a severe shortfall relative to the estimate, or a reported
    prompt sitting at the known effective window while the estimate is larger.
    """
    if not reported_input_tokens or reported_input_tokens <= 0:
        return False
    if estimated_prompt_tokens < MIN_TRUNCATION_ESTIMATE:
        return False
    if context_window and context_window > 0:
        near_window = reported_input_tokens >= context_window * TRUNCATION_WINDOW_RATIO
        estimate_larger = estimated_prompt_tokens > reported_input_tokens * TRUNCATION_WINDOW_MARGIN
        if near_window and estimate_larger:
            return True
    return reported_input_tokens < estimated_prompt_tokens * TRUNCATION_SHORTFALL_RATIO


__all__ = [
    "CHARS_PER_TOKEN",
    "MIN_TRUNCATION_ESTIMATE",
    "TRUNCATION_SHORTFALL_RATIO",
    "TRUNCATION_WINDOW_MARGIN",
    "TRUNCATION_WINDOW_RATIO",
    "estimate_request_tokens",
    "estimate_tokens",
    "is_silently_truncated",
]
