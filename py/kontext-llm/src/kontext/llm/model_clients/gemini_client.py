"""Google GenAI (Gemini API and Vertex AI) model client."""

from __future__ import annotations

import contextlib
import os
from collections.abc import AsyncIterator
from typing import Any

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
from kontext.llm.provider_definitions import get_project_id_env_var, get_region_env_var

from .base import ModelClientSettings, as_int, field_of, new_tool_call_id

__all__ = [
    "GeminiClient",
    "build_gemini_config",
    "build_gemini_contents",
    "create_gemini_client",
    "extract_gemini_usage",
    "translate_gemini_stream",
]

_STOP_REASONS: dict[str, ModelStopReason] = {
    "STOP": "stop",
    "MAX_TOKENS": "length",
    "SAFETY": "content_filter",
    "RECITATION": "content_filter",
    "BLOCKLIST": "content_filter",
    "PROHIBITED_CONTENT": "content_filter",
    "SPII": "content_filter",
    "MALFORMED_FUNCTION_CALL": "error",
}


def _require_genai_types() -> Any:
    try:
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError(
            "Gemini provider requires additional dependencies: install the 'gemini' "
            f"provider extra (e.g. kontext-llm[gemini] or kontext-studio[gemini]). {exc}"
        ) from exc
    return types


def build_gemini_contents(request: ModelRequest) -> list[Any]:
    """Translate neutral messages to google-genai ``Content`` objects."""
    types = _require_genai_types()
    contents: list[Any] = []
    for message in request.messages:
        role, parts = _gemini_role_and_parts(message, types)
        if not parts:
            continue
        if contents and contents[-1].role == role:
            contents[-1] = types.Content(role=role, parts=[*contents[-1].parts, *parts])
        else:
            contents.append(types.Content(role=role, parts=parts))
    return contents


def _gemini_role_and_parts(message: ModelMessage, types: Any) -> tuple[str, list[Any]]:
    if message.role == "assistant":
        if message.provider_state is not None:
            native_parts = message.provider_state.get("parts")
            if isinstance(native_parts, list) and native_parts:
                return "model", [
                    types.Part.model_validate(part) if isinstance(part, dict) else part
                    for part in native_parts
                ]
        parts: list[Any] = []
        for part in message.parts:
            if isinstance(part, TextPart) and part.text:
                parts.append(types.Part.from_text(text=part.text))
            elif isinstance(part, ToolCallPart):
                parts.append(
                    types.Part(
                        function_call=types.FunctionCall(
                            name=part.tool_name,
                            args=part.arguments,
                            id=part.tool_call_id,
                        )
                    )
                )
        return "model", parts
    if message.role == "tool":
        parts = []
        for part in message.parts:
            if isinstance(part, ToolResultPart):
                response = {"error": part.content} if part.is_error else {"result": part.content}
                parts.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=part.tool_name,
                            response=response,
                            id=part.tool_call_id,
                        )
                    )
                )
        return "user", parts
    parts = [
        types.Part.from_text(text=part.text)
        for part in message.parts
        if isinstance(part, TextPart) and part.text
    ]
    return "user", parts


def build_gemini_config(request: ModelRequest, settings: ModelClientSettings) -> Any:
    """Build the ``GenerateContentConfig`` for one request (or ``None``)."""
    types = _require_genai_types()
    config_kwargs: dict[str, Any] = {}
    if request.system:
        config_kwargs["system_instruction"] = request.system
    max_tokens = (
        request.max_tokens if request.max_tokens is not None else settings.default_max_tokens
    )
    if max_tokens is not None:
        config_kwargs["max_output_tokens"] = max_tokens
    if request.tools:
        declarations = [
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description,
                parameters=tool.parameters,
            )
            for tool in request.tools
        ]
        config_kwargs["tools"] = [types.Tool(function_declarations=declarations)]
    if not config_kwargs:
        return None
    return types.GenerateContentConfig(**config_kwargs)


def extract_gemini_usage(metadata: Any) -> ModelUsage | None:
    if metadata is None:
        return None
    input_tokens = as_int(field_of(metadata, "prompt_token_count"))
    output_tokens = as_int(field_of(metadata, "candidates_token_count"))
    if input_tokens == 0 and output_tokens == 0:
        return None
    cache_read = as_int(field_of(metadata, "cached_content_token_count")) or None
    reasoning = as_int(field_of(metadata, "thoughts_token_count")) or None
    total = as_int(field_of(metadata, "total_token_count")) or input_tokens + output_tokens
    return ModelUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total,
        cache_read_tokens=cache_read,
        reasoning_tokens=reasoning,
    )


def _map_stop_reason(raw: str | None, *, has_tool_calls: bool) -> ModelStopReason:
    if raw is None:
        return "tool_calls" if has_tool_calls else "stop"
    mapped = _STOP_REASONS.get(raw.upper(), "stop")
    if has_tool_calls and mapped == "stop":
        return "tool_calls"
    return mapped


async def translate_gemini_stream(stream: Any) -> AsyncIterator[ModelStreamEvent]:
    usage: ModelUsage | None = None
    finish_reason: str | None = None
    provider_parts: list[dict[str, Any]] = []
    saw_tool_calls = False

    async for chunk in stream:
        candidates = field_of(chunk, "candidates") or []
        if candidates:
            candidate = candidates[0]
            content = field_of(candidate, "content")
            parts = field_of(content, "parts") if content is not None else None
            for part in parts or []:
                function_call = field_of(part, "function_call")
                if function_call is not None:
                    saw_tool_calls = True
                    raw_args = field_of(function_call, "args")
                    arguments = dict(raw_args) if isinstance(raw_args, dict) else {}
                    yield ToolCallCompleted(
                        tool_call_id=str(field_of(function_call, "id") or new_tool_call_id()),
                        tool_name=str(field_of(function_call, "name") or ""),
                        arguments=arguments,
                    )
                else:
                    text = field_of(part, "text")
                    if isinstance(text, str) and text:
                        if field_of(part, "thought"):
                            yield ReasoningDelta(text=text)
                        else:
                            yield TextDelta(text=text)
                dump = getattr(part, "model_dump", None)
                if callable(dump):
                    dumped = dump(mode="json", exclude_none=True)
                    if isinstance(dumped, dict):
                        provider_parts.append(dumped)
            finish = field_of(candidate, "finish_reason")
            if finish is not None:
                finish_reason = str(getattr(finish, "value", finish))
        chunk_usage = getattr(chunk, "usage_metadata", None)
        if chunk_usage is not None:
            extracted = extract_gemini_usage(chunk_usage)
            if extracted is not None:
                usage = extracted

    if usage is not None:
        yield usage
    yield ModelCompleted(
        stop_reason=_map_stop_reason(finish_reason, has_tool_calls=saw_tool_calls),
        provider_state={"parts": provider_parts} if provider_parts else None,
    )


class GeminiClient:
    """``ModelClient`` for Gemini API and Vertex AI."""

    def __init__(self, settings: ModelClientSettings) -> None:
        self.settings = settings

    def _make_client(self) -> Any:
        _require_genai_types()
        from google import genai

        settings = self.settings
        if settings.adapter_type == "google_vertex_native":
            resolved = settings.resolved_config
            project_var = get_project_id_env_var(settings.provider) or "GOOGLE_CLOUD_PROJECT"
            location_var = get_region_env_var(settings.provider) or "GOOGLE_CLOUD_LOCATION"
            project = resolved.project_id or os.getenv(project_var)
            location = resolved.location or os.getenv(location_var)
            kwargs: dict[str, Any] = {
                "vertexai": True,
                "project": project,
                "location": location,
            }
            if settings.api_key:
                kwargs["api_key"] = settings.api_key
            return genai.Client(**kwargs)
        if not settings.api_key:
            raise ValueError(f"Provider '{settings.provider}' requires an API key")
        kwargs = {"api_key": settings.api_key}
        if settings.base_url:
            kwargs["http_options"] = {"base_url": settings.base_url}
        return genai.Client(**kwargs)

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]:
        client: Any = None
        try:
            contents = build_gemini_contents(request)
            config = build_gemini_config(request, self.settings)
            client = self._make_client()
            stream = await client.aio.models.generate_content_stream(
                model=self.settings.model_id,
                contents=contents,
                config=config,
            )
            async for event in translate_gemini_stream(stream):
                yield event
        except Exception as exc:
            from .errors import failed_from_exception

            failure: ModelFailed = failed_from_exception(exc)
            yield failure
        finally:
            if client is not None:
                with contextlib.suppress(Exception):
                    await client.aio.aclose()


def create_gemini_client(settings: ModelClientSettings) -> GeminiClient:
    try:
        from google import genai  # noqa: F401
    except ImportError as exc:  # pragma: no cover - optional extra
        raise RuntimeError(
            "Gemini provider requires additional dependencies: install the 'gemini' "
            f"provider extra (e.g. kontext-llm[gemini] or kontext-studio[gemini]). {exc}"
        ) from exc
    return GeminiClient(settings)
