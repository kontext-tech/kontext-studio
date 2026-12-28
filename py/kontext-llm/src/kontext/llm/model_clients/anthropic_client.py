"""Anthropic Messages API model client."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from kontext.common.contracts import (
    ModelCompleted,
    ModelFailed,
    ModelMessage,
    ModelRequest,
    ModelStopReason,
    ModelStreamEvent,
    ModelUsage,
    ReasoningDelta,
    TextDelta,
    TextPart,
    ToolCallCompleted,
    ToolCallPart,
    ToolResultPart,
)

from .base import ModelClientSettings, parse_tool_arguments
from .errors import failed_from_exception

if TYPE_CHECKING:
    from anthropic import AsyncAnthropic

__all__ = [
    "AnthropicClient",
    "AnthropicStreamTranslator",
    "build_anthropic_messages",
    "build_anthropic_tools",
    "create_anthropic_client",
]

_DEFAULT_MAX_TOKENS = 8192

_STOP_REASONS: dict[str, ModelStopReason] = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "tool_use": "tool_calls",
    "max_tokens": "length",
    "model_context_window_exceeded": "length",
    "refusal": "content_filter",
}


def build_anthropic_messages(request: ModelRequest) -> list[dict[str, Any]]:
    """Translate neutral messages to Anthropic Messages API messages."""
    messages: list[dict[str, Any]] = []
    for message in request.messages:
        role, blocks = _anthropic_role_and_blocks(message)
        if not blocks:
            continue
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"].extend(blocks)
        else:
            messages.append({"role": role, "content": list(blocks)})
    return messages


def _anthropic_role_and_blocks(message: ModelMessage) -> tuple[str, list[dict[str, Any]]]:
    if message.role == "assistant":
        if message.provider_state is not None:
            native_blocks = message.provider_state.get("content")
            if isinstance(native_blocks, list) and native_blocks:
                return "assistant", [
                    dict(block) for block in native_blocks if isinstance(block, dict)
                ]
        blocks: list[dict[str, Any]] = []
        for part in message.parts:
            if isinstance(part, TextPart) and part.text:
                blocks.append({"type": "text", "text": part.text})
            elif isinstance(part, ToolCallPart):
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": part.tool_call_id,
                        "name": part.tool_name,
                        "input": part.arguments,
                    }
                )
        return "assistant", blocks
    if message.role == "tool":
        blocks = []
        for part in message.parts:
            if isinstance(part, ToolResultPart):
                block: dict[str, Any] = {
                    "type": "tool_result",
                    "tool_use_id": part.tool_call_id,
                    "content": part.content or "(no output)",
                }
                if part.is_error:
                    block["is_error"] = True
                blocks.append(block)
        return "user", blocks
    blocks = [
        {"type": "text", "text": part.text}
        for part in message.parts
        if isinstance(part, TextPart) and part.text
    ]
    return "user", blocks


def build_anthropic_tools(request: ModelRequest) -> list[dict[str, Any]]:
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.parameters,
        }
        for tool in request.tools
    ]


def _map_stop_reason(raw: str | None, *, has_tool_calls: bool) -> ModelStopReason:
    if raw is None:
        return "tool_calls" if has_tool_calls else "stop"
    mapped = _STOP_REASONS.get(raw, "stop")
    if has_tool_calls and mapped == "stop":
        return "tool_calls"
    return mapped


class AnthropicStreamTranslator:
    """Stateful translation of Anthropic raw stream events to neutral events."""

    def __init__(self) -> None:
        self._blocks: dict[int, dict[str, Any]] = {}
        self._tool_inputs: dict[int, str] = {}
        self._input_tokens = 0
        self._output_tokens = 0
        self._cache_read: int | None = None
        self._cache_write: int | None = None
        self._stop_reason: str | None = None
        self._saw_tool_use = False

    def feed(self, event: object) -> list[ModelStreamEvent]:
        event_type = getattr(event, "type", None)
        if event_type == "message_start":
            self._record_start_usage(getattr(event, "message", None))
            return []
        if event_type == "content_block_start":
            return self._start_block(event)
        if event_type == "content_block_delta":
            return self._delta_block(event)
        if event_type == "content_block_stop":
            return self._stop_block(event)
        if event_type == "message_delta":
            self._record_delta(event)
        return []

    def finish(self) -> list[ModelStreamEvent]:
        events: list[ModelStreamEvent] = []
        cache_read = self._cache_read or 0
        cache_write = self._cache_write or 0
        # Anthropic's input_tokens excludes cache read/creation tokens.
        input_tokens = self._input_tokens + cache_read + cache_write
        if input_tokens or self._output_tokens:
            events.append(
                ModelUsage(
                    input_tokens=input_tokens,
                    output_tokens=self._output_tokens,
                    total_tokens=input_tokens + self._output_tokens,
                    cache_read_tokens=cache_read or None,
                    cache_write_tokens=cache_write or None,
                )
            )
        blocks = [self._blocks[index] for index in sorted(self._blocks)]
        provider_state = {"content": blocks} if blocks else None
        events.append(
            ModelCompleted(
                stop_reason=_map_stop_reason(self._stop_reason, has_tool_calls=self._saw_tool_use),
                provider_state=provider_state,
            )
        )
        return events

    def _record_start_usage(self, message: object) -> None:
        usage = getattr(message, "usage", None)
        if usage is None:
            return
        self._input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
        self._output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
        cache_read = getattr(usage, "cache_read_input_tokens", None)
        cache_write = getattr(usage, "cache_creation_input_tokens", None)
        if isinstance(cache_read, int):
            self._cache_read = cache_read
        if isinstance(cache_write, int):
            self._cache_write = cache_write

    def _start_block(self, event: object) -> list[ModelStreamEvent]:
        index = int(getattr(event, "index", 0) or 0)
        block = getattr(event, "content_block", None)
        block_type = getattr(block, "type", None)
        if block_type == "text":
            self._blocks[index] = {"type": "text", "text": ""}
        elif block_type == "thinking":
            self._blocks[index] = {"type": "thinking", "thinking": ""}
        elif block_type == "redacted_thinking":
            self._blocks[index] = {
                "type": "redacted_thinking",
                "data": getattr(block, "data", None),
            }
        elif block_type == "tool_use":
            self._saw_tool_use = True
            tool_id = getattr(block, "id", None) or f"call_{uuid4().hex}"
            self._blocks[index] = {
                "type": "tool_use",
                "id": str(tool_id),
                "name": str(getattr(block, "name", None) or ""),
                "input": {},
            }
            self._tool_inputs[index] = ""
        return []

    def _delta_block(self, event: object) -> list[ModelStreamEvent]:
        index = int(getattr(event, "index", 0) or 0)
        delta = getattr(event, "delta", None)
        delta_type = getattr(delta, "type", None)
        block = self._blocks.get(index)
        if delta_type == "text_delta":
            text = getattr(delta, "text", "") or ""
            if block is not None and block.get("type") == "text":
                block["text"] += text
            return [TextDelta(text=text)] if text else []
        if delta_type == "thinking_delta":
            text = getattr(delta, "thinking", "") or ""
            if block is not None and block.get("type") == "thinking":
                block["thinking"] += text
            return [ReasoningDelta(text=text)] if text else []
        if delta_type == "signature_delta":
            signature = getattr(delta, "signature", "") or ""
            if block is not None and block.get("type") == "thinking":
                block["signature"] = str(block.get("signature", "")) + signature
            return []
        if delta_type == "input_json_delta":
            partial = getattr(delta, "partial_json", "") or ""
            self._tool_inputs[index] = self._tool_inputs.get(index, "") + partial
        return []

    def _stop_block(self, event: object) -> list[ModelStreamEvent]:
        index = int(getattr(event, "index", 0) or 0)
        block = self._blocks.get(index)
        if block is None or block.get("type") != "tool_use":
            return []
        arguments = parse_tool_arguments(self._tool_inputs.pop(index, ""))
        block["input"] = arguments
        return [
            ToolCallCompleted(
                tool_call_id=str(block["id"]),
                tool_name=str(block["name"]),
                arguments=arguments,
            )
        ]

    def _record_delta(self, event: object) -> None:
        delta = getattr(event, "delta", None)
        stop_reason = getattr(delta, "stop_reason", None) if delta is not None else None
        if isinstance(stop_reason, str) and stop_reason:
            self._stop_reason = stop_reason
        usage = getattr(event, "usage", None)
        if usage is None:
            return
        output_tokens = getattr(usage, "output_tokens", None)
        if isinstance(output_tokens, int):
            self._output_tokens = output_tokens
        input_tokens = getattr(usage, "input_tokens", None)
        if isinstance(input_tokens, int) and input_tokens:
            self._input_tokens = input_tokens


class AnthropicClient:
    """``ModelClient`` for Anthropic's Messages API."""

    def __init__(self, settings: ModelClientSettings) -> None:
        self.settings = settings

    def _make_client(self) -> AsyncAnthropic:
        from anthropic import AsyncAnthropic

        kwargs: dict[str, Any] = {"api_key": self.settings.api_key or "not-set"}
        if self.settings.base_url:
            kwargs["base_url"] = self.settings.base_url
        return AsyncAnthropic(**kwargs)

    def _build_kwargs(self, request: ModelRequest) -> dict[str, Any]:
        settings = self.settings
        max_tokens = (
            request.max_tokens
            if request.max_tokens is not None
            else (settings.default_max_tokens or _DEFAULT_MAX_TOKENS)
        )
        kwargs: dict[str, Any] = {
            "model": settings.model_id,
            "max_tokens": max_tokens,
            "messages": build_anthropic_messages(request),
        }
        if request.system:
            kwargs["system"] = request.system
        tools = build_anthropic_tools(request)
        if tools:
            kwargs["tools"] = tools
        return kwargs

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]:
        try:
            kwargs = self._build_kwargs(request)
            async with (
                self._make_client() as client,
                client.messages.stream(**kwargs) as stream,
            ):
                translator = AnthropicStreamTranslator()
                async for event in stream:
                    for translated in translator.feed(event):
                        yield translated
                for translated in translator.finish():
                    yield translated
        except Exception as exc:
            failure: ModelFailed = failed_from_exception(exc)
            yield failure


def create_anthropic_client(settings: ModelClientSettings) -> AnthropicClient:
    try:
        import anthropic  # noqa: F401
    except ImportError as exc:  # pragma: no cover - core dependency
        raise RuntimeError(
            "Anthropic provider requires the 'anthropic' dependency: "
            f"{exc}. Install with `uv sync`."
        ) from exc
    return AnthropicClient(settings)
