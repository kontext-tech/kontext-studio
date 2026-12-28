"""OpenAI-compatible chat-completions client.

Covers the native OpenAI adapter, Azure OpenAI, and every
``openai_compatible``/``ollama_native`` connection kind (OpenRouter, DeepSeek,
Mistral, Ollama, LM Studio, Ollama Cloud's ``/v1`` endpoint and custom
endpoints). Only the transport configuration differs; request and stream
translation is shared.
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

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
from kontext.llm.provider_definitions import get_api_version_env_var
from kontext.llm.provider_resolution import normalize_reasoning_kwargs

from .base import (
    ModelClientSettings,
    as_int,
    as_sequence,
    field_of,
    new_tool_call_id,
    parse_tool_arguments,
)
from .errors import extract_error_message, failed_from_exception

if TYPE_CHECKING:
    from openai import AsyncAzureOpenAI, AsyncOpenAI

__all__ = [
    "OpenAIClient",
    "build_openai_messages",
    "build_openai_request_kwargs",
    "build_openai_tools",
    "create_openai_client",
    "extract_openai_usage",
    "translate_chat_stream",
]

_STRICT_ADAPTERS = frozenset({"openai_native", "azure_native"})

_STOP_REASONS: dict[str, ModelStopReason] = {
    "stop": "stop",
    "end_turn": "stop",
    "length": "length",
    "max_tokens": "length",
    "content_filter": "content_filter",
    "tool_calls": "tool_calls",
    "function_call": "tool_calls",
    "tool_use": "tool_calls",
}


@dataclass(slots=True)
class _PendingToolCall:
    index: int
    tool_call_id: str = ""
    tool_name: str = ""
    arguments_json: str = ""


def build_openai_messages(request: ModelRequest) -> list[dict[str, Any]]:
    """Translate neutral messages to OpenAI chat-completions messages."""
    messages: list[dict[str, Any]] = []
    if request.system:
        messages.append({"role": "system", "content": request.system})
    for message in request.messages:
        _append_openai_message(messages, message)
    return messages


def _append_openai_message(messages: list[dict[str, Any]], message: ModelMessage) -> None:
    if message.role == "user":
        text = "".join(part.text for part in message.parts if isinstance(part, TextPart))
        messages.append({"role": "user", "content": text})
        return
    if message.role == "assistant":
        text = "".join(part.text for part in message.parts if isinstance(part, TextPart))
        tool_calls = [
            {
                "id": part.tool_call_id,
                "type": "function",
                "function": {
                    "name": part.tool_name,
                    "arguments": _dump_arguments(part.arguments),
                },
            }
            for part in message.parts
            if isinstance(part, ToolCallPart)
        ]
        entry: dict[str, Any] = {"role": "assistant"}
        if text:
            entry["content"] = text
        if tool_calls:
            entry["tool_calls"] = tool_calls
        if "content" not in entry and not tool_calls:
            entry["content"] = ""
        messages.append(entry)
        return
    if message.role == "tool":
        for part in message.parts:
            if isinstance(part, ToolResultPart):
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": part.tool_call_id,
                        "content": part.content or "(no output)",
                    }
                )


def _dump_arguments(arguments: dict[str, Any]) -> str:
    return json.dumps(arguments, ensure_ascii=False, separators=(",", ":"))


def build_openai_tools(
    request: ModelRequest, *, strict_supported: bool = False
) -> list[dict[str, Any]]:
    tools: list[dict[str, Any]] = []
    for tool in request.tools:
        function: dict[str, Any] = {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        }
        if tool.strict and strict_supported:
            function["strict"] = True
        tools.append({"type": "function", "function": function})
    return tools


def build_openai_request_kwargs(
    settings: ModelClientSettings, request: ModelRequest
) -> dict[str, Any]:
    """Build ``chat.completions.create`` kwargs for the provider family."""
    kwargs: dict[str, Any] = {
        "model": settings.model_id,
        "messages": build_openai_messages(request),
        "stream": True,
    }
    tools = build_openai_tools(request, strict_supported=settings.adapter_type in _STRICT_ADAPTERS)
    if tools:
        kwargs["tools"] = tools
    max_tokens = (
        request.max_tokens if request.max_tokens is not None else settings.default_max_tokens
    )
    if max_tokens is not None:
        if settings.adapter_type == "openai_native":
            kwargs["max_completion_tokens"] = max_tokens
        else:
            kwargs["max_tokens"] = max_tokens
    effort = request.reasoning_effort or settings.reasoning_effort
    kwargs.update(normalize_reasoning_kwargs(settings.provider, effort))
    # Every OpenAI-compatible chat-completions stream supports requesting usage
    # in the final chunk; the loop needs it for live token totals. The client
    # falls back without stream_options if a compatible server rejects it.
    kwargs["stream_options"] = {"include_usage": True}
    return kwargs


def extract_openai_usage(usage: object) -> ModelUsage | None:
    """Normalize an OpenAI-style usage object to ``ModelUsage``."""
    if usage is None:
        return None
    input_tokens = as_int(field_of(usage, "prompt_tokens"))
    output_tokens = as_int(field_of(usage, "completion_tokens"))
    if input_tokens == 0 and output_tokens == 0:
        return None
    prompt_details = field_of(usage, "prompt_tokens_details")
    completion_details = field_of(usage, "completion_tokens_details")
    cache_read = as_int(field_of(prompt_details, "cached_tokens")) if prompt_details else 0
    reasoning = (
        as_int(field_of(completion_details, "reasoning_tokens")) if completion_details else 0
    )
    total = as_int(field_of(usage, "total_tokens")) or input_tokens + output_tokens
    return ModelUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total,
        cache_read_tokens=cache_read or None,
        reasoning_tokens=reasoning or None,
    )


def _map_stop_reason(raw: str | None, *, has_tool_calls: bool) -> ModelStopReason:
    if raw is None:
        return "tool_calls" if has_tool_calls else "stop"
    mapped = _STOP_REASONS.get(raw.lower(), "stop")
    if has_tool_calls and mapped == "stop":
        return "tool_calls"
    return mapped


async def translate_chat_stream(
    stream: AsyncIterable[object],
) -> AsyncIterator[ModelStreamEvent]:
    """Translate OpenAI chat-completion chunks into neutral stream events."""
    pending: dict[int, _PendingToolCall] = {}
    usage: ModelUsage | None = None
    finish_reason: str | None = None

    async for chunk in stream:
        chunk_usage = field_of(chunk, "usage")
        if chunk_usage is not None:
            extracted = extract_openai_usage(chunk_usage)
            if extracted is not None:
                usage = extracted
        choices = as_sequence(field_of(chunk, "choices"))
        for choice in choices:
            delta = field_of(choice, "delta")
            if delta is not None:
                text = field_of(delta, "content")
                if isinstance(text, str) and text:
                    yield TextDelta(text=text)
                reasoning = field_of(delta, "reasoning_content", "reasoning")
                if isinstance(reasoning, str) and reasoning:
                    yield ReasoningDelta(text=reasoning)
                for position, tool_call in enumerate(as_sequence(field_of(delta, "tool_calls"))):
                    index = field_of(tool_call, "index")
                    slot = index if isinstance(index, int) else position
                    entry = pending.get(slot)
                    if entry is None:
                        entry = _PendingToolCall(index=slot)
                        pending[slot] = entry
                    call_id = field_of(tool_call, "id")
                    if isinstance(call_id, str) and call_id:
                        entry.tool_call_id = call_id
                    function = field_of(tool_call, "function")
                    if function is not None:
                        name = field_of(function, "name")
                        if isinstance(name, str) and name:
                            entry.tool_name = name
                        arguments = field_of(function, "arguments")
                        if isinstance(arguments, str):
                            entry.arguments_json += arguments
            reason = field_of(choice, "finish_reason")
            if isinstance(reason, str) and reason:
                finish_reason = reason

    for slot in sorted(pending):
        entry = pending[slot]
        yield ToolCallCompleted(
            tool_call_id=entry.tool_call_id or new_tool_call_id(),
            tool_name=entry.tool_name,
            arguments=parse_tool_arguments(entry.arguments_json),
        )
    if usage is not None:
        yield usage
    yield ModelCompleted(stop_reason=_map_stop_reason(finish_reason, has_tool_calls=bool(pending)))


class OpenAIClient:
    """``ModelClient`` for the OpenAI chat-completions family."""

    def __init__(self, settings: ModelClientSettings) -> None:
        self.settings = settings

    def _make_client(self) -> AsyncOpenAI | AsyncAzureOpenAI:
        settings = self.settings
        if settings.adapter_type == "azure_native":
            from openai import AsyncAzureOpenAI

            api_version_var = get_api_version_env_var(settings.provider) or "OPENAI_API_VERSION"
            api_version = settings.resolved_config.api_version or os.getenv(api_version_var)
            endpoint = settings.base_url or os.getenv("AZURE_OPENAI_ENDPOINT")
            if not endpoint:
                raise ValueError(
                    "Azure OpenAI requires an endpoint (endpointBaseUrl or AZURE_OPENAI_ENDPOINT)"
                )
            if not api_version:
                raise ValueError(
                    f"Azure OpenAI requires an API version (apiVersion or {api_version_var})"
                )
            return AsyncAzureOpenAI(
                api_key=settings.api_key or "not-set",
                azure_endpoint=endpoint,
                api_version=api_version,
            )

        from openai import AsyncOpenAI

        base_url = settings.base_url
        if settings.adapter_type in {"openai_compatible", "ollama_native"} and not base_url:
            raise ValueError(
                f"Provider '{settings.provider}' requires a base URL "
                "(endpointBaseUrl or provider configuration)"
            )
        default_key = "ollama" if settings.provider == "ollama" else "not-set"
        kwargs: dict[str, Any] = {"api_key": settings.api_key or default_key}
        if base_url:
            kwargs["base_url"] = base_url
        return AsyncOpenAI(**kwargs)

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]:
        try:
            kwargs = build_openai_request_kwargs(self.settings, request)
            async with self._make_client() as client:
                try:
                    stream = await client.chat.completions.create(**kwargs)
                except Exception as exc:
                    if not _rejects_stream_options(exc, kwargs):
                        raise
                    fallback_kwargs = dict(kwargs)
                    fallback_kwargs.pop("stream_options", None)
                    stream = await client.chat.completions.create(**fallback_kwargs)
                async for event in translate_chat_stream(stream):
                    yield event
        except Exception as exc:
            failure: ModelFailed = failed_from_exception(exc)
            yield failure


def _rejects_stream_options(exc: Exception, kwargs: dict[str, Any]) -> bool:
    if "stream_options" not in kwargs:
        return False
    message = f"{extract_error_message(exc)} {exc}".lower()
    if "stream_options" in message or "include_usage" in message:
        return True
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and error.get("param") == "stream_options":
            return True
    return False


def create_openai_client(settings: ModelClientSettings) -> OpenAIClient:
    try:
        import openai  # noqa: F401
    except ImportError as exc:  # pragma: no cover - core dependency
        raise RuntimeError(
            "OpenAI-compatible providers require the 'openai' dependency: "
            f"{exc}. Install with `uv sync`."
        ) from exc
    return OpenAIClient(settings)
