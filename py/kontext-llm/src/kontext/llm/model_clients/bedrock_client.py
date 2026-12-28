"""AWS Bedrock Converse streaming client (opt-in ``bedrock`` extra)."""

from __future__ import annotations

import asyncio
import contextlib
import os
import threading
from collections.abc import AsyncIterator, Iterator, Mapping
from typing import Any, Protocol, cast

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
from kontext.llm.provider_definitions import get_region_env_var

from .base import (
    ModelClientSettings,
    as_int,
    new_tool_call_id,
    parse_tool_arguments,
)
from .errors import failed_from_exception


class _BedrockEventStream(Protocol):
    def __iter__(self) -> Iterator[object]: ...
    def close(self) -> None: ...


class _BedrockRuntimeClient(Protocol):
    def converse_stream(self, **kwargs: object) -> Mapping[str, object]: ...


__all__ = [
    "BedrockClient",
    "BedrockStreamTranslator",
    "build_bedrock_messages",
    "build_bedrock_request_kwargs",
    "create_bedrock_client",
]

_STOP_REASONS: dict[str, ModelStopReason] = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "tool_use": "tool_calls",
    "max_tokens": "length",
    "model_context_window_exceeded": "length",
    "guardrail_intervened": "content_filter",
    "content_filtered": "content_filter",
}


def build_bedrock_messages(request: ModelRequest) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for message in request.messages:
        role, blocks = _bedrock_role_and_blocks(message)
        if not blocks:
            continue
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"].extend(blocks)
        else:
            messages.append({"role": role, "content": list(blocks)})
    return messages


def _bedrock_role_and_blocks(message: ModelMessage) -> tuple[str, list[dict[str, Any]]]:
    if message.role == "assistant":
        blocks: list[dict[str, Any]] = []
        for part in message.parts:
            if isinstance(part, TextPart) and part.text:
                blocks.append({"text": part.text})
            elif isinstance(part, ToolCallPart):
                blocks.append(
                    {
                        "toolUse": {
                            "toolUseId": part.tool_call_id,
                            "name": part.tool_name,
                            "input": part.arguments,
                        }
                    }
                )
        return "assistant", blocks
    if message.role == "tool":
        blocks = []
        for part in message.parts:
            if isinstance(part, ToolResultPart):
                tool_result: dict[str, Any] = {
                    "toolUseId": part.tool_call_id,
                    "content": [{"text": part.content or "(no output)"}],
                }
                if part.is_error:
                    tool_result["status"] = "error"
                blocks.append({"toolResult": tool_result})
        return "user", blocks
    blocks = [
        {"text": part.text} for part in message.parts if isinstance(part, TextPart) and part.text
    ]
    return "user", blocks


def build_bedrock_request_kwargs(
    settings: ModelClientSettings, request: ModelRequest
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "modelId": settings.model_id,
        "messages": build_bedrock_messages(request),
    }
    if request.system:
        kwargs["system"] = [{"text": request.system}]
    if request.tools:
        kwargs["toolConfig"] = {
            "tools": [
                {
                    "toolSpec": {
                        "name": tool.name,
                        "description": tool.description,
                        "inputSchema": {"json": tool.parameters},
                    }
                }
                for tool in request.tools
            ]
        }
    max_tokens = (
        request.max_tokens if request.max_tokens is not None else settings.default_max_tokens
    )
    if max_tokens is not None:
        kwargs["inferenceConfig"] = {"maxTokens": max_tokens}
    return kwargs


def _extract_bedrock_usage(usage: Mapping[str, object]) -> ModelUsage | None:
    input_tokens = as_int(usage.get("inputTokens"))
    output_tokens = as_int(usage.get("outputTokens"))
    if input_tokens == 0 and output_tokens == 0:
        return None
    total = as_int(usage.get("totalTokens")) or input_tokens + output_tokens
    cache_read = as_int(usage.get("cacheReadInputTokens")) or None
    cache_write = as_int(usage.get("cacheWriteInputTokens")) or None
    return ModelUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
    )


def _map_stop_reason(raw: str | None, *, has_tool_calls: bool) -> ModelStopReason:
    if raw is None:
        return "tool_calls" if has_tool_calls else "stop"
    mapped = _STOP_REASONS.get(raw, "stop")
    if has_tool_calls and mapped == "stop":
        return "tool_calls"
    return mapped


class BedrockStreamTranslator:
    """Translate Bedrock ``converse_stream`` events to neutral stream events."""

    def __init__(self) -> None:
        self._blocks: dict[int, dict[str, str]] = {}
        self._tool_inputs: dict[int, str] = {}
        self._usage: ModelUsage | None = None
        self._stop_reason: str | None = None
        self._saw_tool_use = False

    def feed(self, event: object) -> list[ModelStreamEvent]:
        if not isinstance(event, dict):
            return []
        if "contentBlockStart" in event:
            return self._start_block(event["contentBlockStart"])
        if "contentBlockDelta" in event:
            return self._delta_block(event["contentBlockDelta"])
        if "contentBlockStop" in event:
            return self._stop_block(event["contentBlockStop"])
        if "messageStop" in event:
            body = event["messageStop"] or {}
            reason = body.get("stopReason") if isinstance(body, dict) else None
            if isinstance(reason, str) and reason:
                self._stop_reason = reason
            return []
        if "metadata" in event:
            metadata = event["metadata"] or {}
            usage = metadata.get("usage") if isinstance(metadata, dict) else None
            if isinstance(usage, dict):
                extracted = _extract_bedrock_usage(usage)
                if extracted is not None:
                    self._usage = extracted
        return []

    def finish(self) -> list[ModelStreamEvent]:
        events: list[ModelStreamEvent] = []
        if self._usage is not None:
            events.append(self._usage)
        events.append(
            ModelCompleted(
                stop_reason=_map_stop_reason(self._stop_reason, has_tool_calls=self._saw_tool_use)
            )
        )
        return events

    def _start_block(self, body: object) -> list[ModelStreamEvent]:
        if not isinstance(body, dict):
            return []
        index = as_int(body.get("contentBlockIndex"))
        start = body.get("start") or {}
        tool_use = start.get("toolUse") if isinstance(start, dict) else None
        if isinstance(tool_use, dict):
            self._saw_tool_use = True
            tool_id = str(tool_use.get("toolUseId") or new_tool_call_id())
            name = str(tool_use.get("name") or "")
            self._blocks[index] = {"id": tool_id, "name": name}
            self._tool_inputs[index] = ""
        return []

    def _delta_block(self, body: object) -> list[ModelStreamEvent]:
        if not isinstance(body, dict):
            return []
        index = as_int(body.get("contentBlockIndex"))
        delta = body.get("delta") or {}
        if not isinstance(delta, dict):
            return []
        events: list[ModelStreamEvent] = []
        text = delta.get("text")
        if isinstance(text, str) and text:
            events.append(TextDelta(text=text))
        reasoning = delta.get("reasoningContent")
        if isinstance(reasoning, dict):
            reasoning_text = reasoning.get("text")
            if isinstance(reasoning_text, str) and reasoning_text:
                events.append(ReasoningDelta(text=reasoning_text))
        tool_delta = delta.get("toolUse")
        if isinstance(tool_delta, dict):
            fragment = tool_delta.get("input")
            if isinstance(fragment, str):
                self._tool_inputs[index] = self._tool_inputs.get(index, "") + fragment
        return events

    def _stop_block(self, body: object) -> list[ModelStreamEvent]:
        if not isinstance(body, dict):
            return []
        index = as_int(body.get("contentBlockIndex"))
        block = self._blocks.pop(index, None)
        if block is None:
            return []
        arguments = parse_tool_arguments(self._tool_inputs.pop(index, ""))
        return [
            ToolCallCompleted(
                tool_call_id=block["id"],
                tool_name=block["name"],
                arguments=arguments,
            )
        ]


class BedrockClient:
    """``ModelClient`` for Bedrock Converse streaming.

    boto3 exposes only a sync streaming API; the client bridges its chunk
    iterator through a daemon thread (client-local, not a runtime concern).
    """

    def __init__(self, settings: ModelClientSettings) -> None:
        self.settings = settings

    def _make_client(self) -> _BedrockRuntimeClient:
        import boto3

        settings = self.settings
        resolved = settings.resolved_config
        credentials = settings.credentials
        region_var = get_region_env_var(settings.provider) or "BEDROCK_REGION"
        region = (
            resolved.region
            or os.getenv(region_var)
            or os.getenv("AWS_REGION")
            or os.getenv("AWS_DEFAULT_REGION")
        )
        kwargs: dict[str, object] = {}
        if region:
            kwargs["region_name"] = region
        access_key = credentials.get("accessKeyId") or os.getenv("AWS_ACCESS_KEY_ID")
        secret_key = credentials.get("secretAccessKey") or os.getenv("AWS_SECRET_ACCESS_KEY")
        session_token = credentials.get("sessionToken") or os.getenv("AWS_SESSION_TOKEN")
        if access_key:
            kwargs["aws_access_key_id"] = access_key
        if secret_key:
            kwargs["aws_secret_access_key"] = secret_key
        if session_token:
            kwargs["aws_session_token"] = session_token
        return cast(_BedrockRuntimeClient, boto3.client("bedrock-runtime", **kwargs))

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]:
        try:
            kwargs = build_bedrock_request_kwargs(self.settings, request)
            client = self._make_client()
            loop = asyncio.get_running_loop()
            queue: asyncio.Queue[object | None] = asyncio.Queue()
            stop_event = threading.Event()

            def _offer(item: object | None) -> None:
                with contextlib.suppress(RuntimeError):
                    loop.call_soon_threadsafe(queue.put_nowait, item)

            def _produce() -> None:
                stream: _BedrockEventStream | None = None
                try:
                    response = client.converse_stream(**kwargs)
                    raw_stream = response.get("stream")
                    if raw_stream is None:
                        raise RuntimeError("Bedrock converse_stream response has no stream")
                    stream = cast(_BedrockEventStream, raw_stream)
                    for event in stream:
                        if stop_event.is_set():
                            break
                        _offer(event)
                except Exception as exc:
                    _offer(exc)
                finally:
                    if stream is not None:
                        with contextlib.suppress(Exception):
                            stream.close()
                    _offer(None)

            threading.Thread(target=_produce, name="bedrock-stream", daemon=True).start()
            translator = BedrockStreamTranslator()
            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    if isinstance(item, BaseException):
                        failure: ModelFailed = failed_from_exception(item)
                        yield failure
                        return
                    for translated in translator.feed(item):
                        yield translated
                for translated in translator.finish():
                    yield translated
            finally:
                stop_event.set()
        except Exception as exc:
            failure = failed_from_exception(exc)
            yield failure


def create_bedrock_client(settings: ModelClientSettings) -> BedrockClient:
    try:
        import boto3  # noqa: F401
    except ImportError as exc:  # pragma: no cover - optional extra
        raise RuntimeError(
            "Bedrock provider requires additional dependencies: install the 'bedrock' "
            f"provider extra (e.g. kontext-llm[bedrock] or kontext-studio[bedrock]). {exc}"
        ) from exc
    return BedrockClient(settings)
