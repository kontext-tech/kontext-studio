from __future__ import annotations

from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

from kontext.common.contracts import (
    ModelCompleted,
    ModelFailed,
    ModelMessage,
    ModelRequest,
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
from kontext.llm.model_clients import resolve_client_settings
from kontext.llm.model_clients.openai_compatible import (
    OpenAIClient,
    build_openai_messages,
    build_openai_request_kwargs,
    build_openai_tools,
    extract_openai_usage,
    translate_chat_stream,
)
from kontext.schema import ModelReasoningEffort

from .test_factory import make_binding


def tool_schema(*, strict: bool = True) -> ModelToolSchema:
    return ModelToolSchema(
        name="search",
        description="Search things",
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
        strict=strict,
    )


def basic_request(
    *, max_tokens: int | None = None, system: str | None = "system prompt"
) -> ModelRequest:
    return ModelRequest(
        system=system,
        messages=(
            ModelMessage(role="user", parts=(TextPart(text="Find the data"),)),
            ModelMessage(
                role="assistant",
                parts=(
                    ReasoningPart(text="thinking"),
                    TextPart(text="Calling search"),
                    ToolCallPart(
                        tool_call_id="call_1", tool_name="search", arguments={"query": "sales"}
                    ),
                ),
            ),
            ModelMessage(
                role="tool",
                parts=(
                    ToolResultPart(
                        tool_call_id="call_1", tool_name="search", content='{"rows": 2}'
                    ),
                ),
            ),
        ),
        tools=(tool_schema(),),
        max_tokens=max_tokens,
    )


def test_build_openai_messages_maps_roles_and_tool_calls() -> None:
    messages = build_openai_messages(basic_request())

    assert messages[0] == {"role": "system", "content": "system prompt"}
    assert messages[1] == {"role": "user", "content": "Find the data"}
    assistant = messages[2]
    assert assistant["role"] == "assistant"
    assert assistant["content"] == "Calling search"
    assert assistant["tool_calls"] == [
        {
            "id": "call_1",
            "type": "function",
            "function": {"name": "search", "arguments": '{"query":"sales"}'},
        }
    ]
    assert messages[3] == {
        "role": "tool",
        "tool_call_id": "call_1",
        "content": '{"rows": 2}',
    }


def test_build_openai_tools_includes_strict_only_when_supported() -> None:
    request = basic_request()

    native_tools = build_openai_tools(request, strict_supported=True)
    compatible_tools = build_openai_tools(request, strict_supported=False)

    assert native_tools[0]["function"]["strict"] is True
    assert "strict" not in compatible_tools[0]["function"]
    assert native_tools[0]["function"]["parameters"] == tool_schema().parameters


def test_request_kwargs_native_uses_max_completion_tokens_and_usage_stream() -> None:
    binding = make_binding()
    settings = resolve_client_settings(resolved_config=binding)
    request = basic_request()

    kwargs = build_openai_request_kwargs(settings, request)

    assert kwargs["model"] == "gpt-4o-mini"
    assert kwargs["max_completion_tokens"] == 16384
    assert kwargs["stream"] is True
    assert kwargs["stream_options"] == {"include_usage": True}
    assert kwargs["tools"][0]["function"]["strict"] is True
    assert "max_tokens" not in kwargs


def test_request_kwargs_compatible_uses_max_tokens_without_strict_but_requests_usage() -> None:
    binding = make_binding(
        connection_kind="deepseek",
        adapter_type="openai_compatible",
        canonical_model_id="deepseek/deepseek-chat",
        provider_model_name="deepseek-chat",
    )
    settings = resolve_client_settings(resolved_config=binding)
    request = basic_request(max_tokens=512)

    kwargs = build_openai_request_kwargs(settings, request)

    assert kwargs["max_tokens"] == 512
    assert "max_completion_tokens" not in kwargs
    assert kwargs["stream_options"] == {"include_usage": True}
    assert "strict" not in kwargs["tools"][0]["function"]
    assert "reasoning_effort" not in kwargs


def test_request_kwargs_maps_reasoning_effort_for_supported_providers() -> None:
    binding = make_binding(
        connection_kind="openrouter",
        adapter_type="openai_compatible",
        canonical_model_id="openai/gpt-4o-mini",
        provider_model_name="openai/gpt-4o-mini",
    )
    settings = resolve_client_settings(resolved_config=binding)
    request = ModelRequest(
        messages=(ModelMessage(role="user", parts=(TextPart(text="hi"),)),),
        reasoning_effort=ModelReasoningEffort.LOW,
    )

    kwargs = build_openai_request_kwargs(settings, request)

    assert kwargs["reasoning_effort"] == "low"


def test_extract_openai_usage_normalizes_details_and_omits_zero_usage() -> None:
    usage = SimpleNamespace(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        prompt_tokens_details=SimpleNamespace(cached_tokens=30),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=5),
    )

    normalized = extract_openai_usage(usage)

    assert normalized == ModelUsage(
        input_tokens=100,
        output_tokens=20,
        total_tokens=120,
        cache_read_tokens=30,
        reasoning_tokens=5,
    )
    assert extract_openai_usage(SimpleNamespace(prompt_tokens=0, completion_tokens=0)) is None
    assert extract_openai_usage(None) is None


def _chunk(
    *,
    content: str | None = None,
    reasoning: str | None = None,
    tool_calls: list[Any] | None = None,
    finish_reason: str | None = None,
    usage: Any = None,
) -> Any:
    extra = {"reasoning_content": reasoning} if reasoning is not None else None
    delta = SimpleNamespace(content=content, tool_calls=tool_calls, model_extra=extra)
    choice = SimpleNamespace(delta=delta, finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice], usage=usage)


def _tool_delta(
    *, index: int, call_id: str | None = None, name: str | None = None, arguments: str | None = None
) -> Any:
    return SimpleNamespace(
        index=index,
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


async def _fake_stream(chunks: list[Any]) -> AsyncIterator[Any]:
    for chunk in chunks:
        yield chunk


async def test_translate_chat_stream_assembles_text_reasoning_tool_calls_and_usage() -> None:
    usage = SimpleNamespace(
        prompt_tokens=10,
        completion_tokens=4,
        total_tokens=14,
        prompt_tokens_details=SimpleNamespace(cached_tokens=3),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=2),
    )
    chunks = [
        _chunk(content="Hel", reasoning="think "),
        _chunk(
            content="lo",
            tool_calls=[_tool_delta(index=0, call_id="call_1", name="search", arguments='{"q":')],
        ),
        _chunk(tool_calls=[_tool_delta(index=0, arguments='"x"}')], finish_reason="tool_calls"),
        _chunk(usage=usage),
    ]

    events = [event async for event in translate_chat_stream(_fake_stream(chunks))]

    assert events == [
        TextDelta(text="Hel"),
        ReasoningDelta(text="think "),
        TextDelta(text="lo"),
        ToolCallCompleted(tool_call_id="call_1", tool_name="search", arguments={"q": "x"}),
        ModelUsage(
            input_tokens=10,
            output_tokens=4,
            total_tokens=14,
            cache_read_tokens=3,
            reasoning_tokens=2,
        ),
        ModelCompleted(stop_reason="tool_calls"),
    ]


async def test_translate_chat_stream_stop_reason_without_tool_calls() -> None:
    chunks = [_chunk(content="Done"), _chunk(finish_reason="length")]

    events = [event async for event in translate_chat_stream(_fake_stream(chunks))]

    assert events[-1] == ModelCompleted(stop_reason="length")


class _StatusError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


async def test_client_reports_configuration_errors_as_failed_events() -> None:
    binding = make_binding(
        connection_kind="openai_compatible",
        adapter_type="openai_compatible",
        canonical_model_id="custom/custom-model",
        provider_model_name="custom-model",
        endpoint_base_url=None,
    )
    client = OpenAIClient(resolve_client_settings(resolved_config=binding))
    request = ModelRequest(messages=(ModelMessage(role="user", parts=(TextPart(text="hi"),)),))

    events = [event async for event in client.stream(request)]

    assert len(events) == 1
    failed = events[0]
    assert isinstance(failed, ModelFailed)
    assert failed.kind == "invalid_request"
    assert "base URL" in failed.message


async def test_client_maps_provider_exception_to_failed_event(monkeypatch: Any) -> None:
    binding = make_binding()
    client = OpenAIClient(resolve_client_settings(resolved_config=binding))
    request = ModelRequest(messages=(ModelMessage(role="user", parts=(TextPart(text="hi"),)),))

    def _raise() -> Any:
        raise _StatusError("bad key", 401)

    monkeypatch.setattr(client, "_make_client", _raise)

    events = [event async for event in client.stream(request)]

    assert events == [ModelFailed(message="bad key", kind="authentication")]


async def test_client_falls_back_when_compatible_provider_rejects_stream_options(
    monkeypatch: Any,
) -> None:
    binding = make_binding(
        connection_kind="ollama",
        adapter_type="openai_compatible",
        canonical_model_id="ollama/qwen",
        provider_model_name="qwen",
    )
    client = OpenAIClient(resolve_client_settings(resolved_config=binding))
    request = ModelRequest(messages=(ModelMessage(role="user", parts=(TextPart(text="hi"),)),))
    calls: list[dict[str, Any]] = []

    class _Completions:
        async def create(self, **kwargs: Any) -> Any:
            calls.append(kwargs)
            if "stream_options" in kwargs:
                raise _StatusError("unsupported parameter: stream_options", 400)
            return _fake_stream([_chunk(content="ok"), _chunk(finish_reason="stop")])

    class _FakeClient:
        chat = SimpleNamespace(completions=_Completions())

        async def __aenter__(self) -> _FakeClient:
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

    monkeypatch.setattr(client, "_make_client", lambda: _FakeClient())

    events = [event async for event in client.stream(request)]

    assert len(calls) == 2
    assert calls[0]["stream_options"] == {"include_usage": True}
    assert "stream_options" not in calls[1]
    assert events == [TextDelta(text="ok"), ModelCompleted(stop_reason="stop")]
