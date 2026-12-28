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
from kontext.llm.model_clients.anthropic_client import (
    AnthropicClient,
    AnthropicStreamTranslator,
    build_anthropic_messages,
    build_anthropic_tools,
)

from .test_factory import make_binding


def _anthropic_binding():
    return make_binding(
        connection_kind="anthropic",
        adapter_type="anthropic_native",
        canonical_model_id="anthropic/custom-model",
        provider_model_name="custom-model",
    )


def _event(event_type: str, **kwargs: Any) -> Any:
    return SimpleNamespace(type=event_type, **kwargs)


def test_build_anthropic_messages_maps_tool_use_results_and_provider_state() -> None:
    request = ModelRequest(
        messages=(
            ModelMessage(role="user", parts=(TextPart(text="Find sales"),)),
            ModelMessage(
                role="assistant",
                parts=(
                    ReasoningPart(text="private"),
                    TextPart(text="Searching"),
                    ToolCallPart(
                        tool_call_id="toolu_1", tool_name="search", arguments={"q": "sales"}
                    ),
                ),
            ),
            ModelMessage(
                role="tool",
                parts=(
                    ToolResultPart(
                        tool_call_id="toolu_1", tool_name="search", content='{"rows": 2}'
                    ),
                    ToolResultPart(
                        tool_call_id="toolu_2",
                        tool_name="execute",
                        content="failed",
                        is_error=True,
                    ),
                ),
            ),
        ),
    )

    messages = build_anthropic_messages(request)

    assert messages[0] == {
        "role": "user",
        "content": [{"type": "text", "text": "Find sales"}],
    }
    assert messages[1] == {
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Searching"},
            {"type": "tool_use", "id": "toolu_1", "name": "search", "input": {"q": "sales"}},
        ],
    }
    assert messages[2] == {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "content": '{"rows": 2}'},
            {
                "type": "tool_result",
                "tool_use_id": "toolu_2",
                "content": "failed",
                "is_error": True,
            },
        ],
    }


def test_build_anthropic_messages_replays_provider_state_native_blocks() -> None:
    native_blocks = [
        {"type": "thinking", "thinking": "plan", "signature": "sig"},
        {"type": "text", "text": "Answer"},
        {"type": "tool_use", "id": "toolu_1", "name": "search", "input": {"q": "x"}},
    ]
    request = ModelRequest(
        messages=(
            ModelMessage(
                role="assistant",
                parts=(TextPart(text="ignored"),),
                provider_state={"content": native_blocks},
            ),
        ),
    )

    messages = build_anthropic_messages(request)

    assert messages == [{"role": "assistant", "content": native_blocks}]


def test_build_anthropic_messages_merges_consecutive_same_role() -> None:
    request = ModelRequest(
        messages=(
            ModelMessage(
                role="tool",
                parts=(ToolResultPart(tool_call_id="a", tool_name="t", content="1"),),
            ),
            ModelMessage(
                role="tool",
                parts=(ToolResultPart(tool_call_id="b", tool_name="t", content="2"),),
            ),
        ),
    )

    messages = build_anthropic_messages(request)

    assert len(messages) == 1
    assert [block["tool_use_id"] for block in messages[0]["content"]] == ["a", "b"]


def test_build_anthropic_tools_uses_input_schema() -> None:
    schema = {"type": "object", "properties": {"q": {"type": "string"}}}
    request = ModelRequest(
        messages=(),
        tools=(ModelToolSchema(name="search", description="Find", parameters=schema),),
    )

    tools = build_anthropic_tools(request)

    assert tools == [{"name": "search", "description": "Find", "input_schema": schema}]


def test_stream_translator_assembles_text_thinking_and_tool_use() -> None:
    translator = AnthropicStreamTranslator()
    events: list[Any] = []
    raw_events = [
        _event(
            "message_start",
            message=SimpleNamespace(
                usage=SimpleNamespace(
                    input_tokens=100,
                    output_tokens=0,
                    cache_read_input_tokens=50,
                    cache_creation_input_tokens=20,
                )
            ),
        ),
        _event(
            "content_block_start",
            index=0,
            content_block=SimpleNamespace(type="thinking"),
        ),
        _event(
            "content_block_delta",
            index=0,
            delta=SimpleNamespace(type="thinking_delta", thinking="plan"),
        ),
        _event(
            "content_block_delta",
            index=0,
            delta=SimpleNamespace(type="signature_delta", signature="sig1"),
        ),
        _event("content_block_stop", index=0),
        _event("content_block_start", index=1, content_block=SimpleNamespace(type="text")),
        _event(
            "content_block_delta",
            index=1,
            delta=SimpleNamespace(type="text_delta", text="Hello"),
        ),
        _event("content_block_stop", index=1),
        _event(
            "content_block_start",
            index=2,
            content_block=SimpleNamespace(type="tool_use", id="toolu_1", name="search"),
        ),
        _event(
            "content_block_delta",
            index=2,
            delta=SimpleNamespace(type="input_json_delta", partial_json='{"q":'),
        ),
        _event(
            "content_block_delta",
            index=2,
            delta=SimpleNamespace(type="input_json_delta", partial_json='"x"}'),
        ),
        _event("content_block_stop", index=2),
        _event(
            "message_delta",
            delta=SimpleNamespace(stop_reason="tool_use"),
            usage=SimpleNamespace(output_tokens=30),
        ),
        _event("message_stop"),
    ]
    for raw in raw_events:
        events.extend(translator.feed(raw))
    events.extend(translator.finish())

    assert events == [
        ReasoningDelta(text="plan"),
        TextDelta(text="Hello"),
        ToolCallCompleted(tool_call_id="toolu_1", tool_name="search", arguments={"q": "x"}),
        ModelUsage(
            input_tokens=100,
            output_tokens=30,
            total_tokens=130,
            cache_read_tokens=50,
            cache_write_tokens=20,
        ),
        ModelCompleted(
            stop_reason="tool_calls",
            provider_state={
                "content": [
                    {"type": "thinking", "thinking": "plan", "signature": "sig1"},
                    {"type": "text", "text": "Hello"},
                    {"type": "tool_use", "id": "toolu_1", "name": "search", "input": {"q": "x"}},
                ]
            },
        ),
    ]


class _FakeStream:
    def __init__(self, events: list[Any]) -> None:
        self._events = events

    async def __aenter__(self) -> _FakeStream:
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False

    async def __aiter__(self) -> AsyncIterator[Any]:
        for event in self._events:
            yield event


class _FakeMessages:
    def __init__(self, events: list[Any], captured: list[dict[str, Any]]) -> None:
        self._events = events
        self._captured = captured

    def stream(self, **kwargs: Any) -> _FakeStream:
        self._captured.append(kwargs)
        return _FakeStream(self._events)


class _FakeAnthropic:
    def __init__(self, events: list[Any], captured: list[dict[str, Any]]) -> None:
        self.messages = _FakeMessages(events, captured)

    async def __aenter__(self) -> _FakeAnthropic:
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False


async def test_client_stream_uses_default_max_tokens_and_forwards_events(monkeypatch: Any) -> None:
    captured: list[dict[str, Any]] = []
    raw_events = [
        _event("content_block_start", index=0, content_block=SimpleNamespace(type="text")),
        _event(
            "content_block_delta",
            index=0,
            delta=SimpleNamespace(type="text_delta", text="Hi"),
        ),
        _event("content_block_stop", index=0),
        _event(
            "message_delta",
            delta=SimpleNamespace(stop_reason="end_turn"),
            usage=SimpleNamespace(output_tokens=1),
        ),
    ]
    client = AnthropicClient(resolve_client_settings(resolved_config=_anthropic_binding()))
    monkeypatch.setattr(client, "_make_client", lambda: _FakeAnthropic(raw_events, captured))
    request = ModelRequest(
        system="Be helpful",
        messages=(ModelMessage(role="user", parts=(TextPart(text="Hello"),)),),
        tools=(ModelToolSchema(name="search", description="Find", parameters={"type": "object"}),),
    )

    events = [event async for event in client.stream(request)]

    assert captured[0]["model"] == "custom-model"
    assert captured[0]["max_tokens"] == 8192
    assert captured[0]["system"] == "Be helpful"
    assert captured[0]["tools"][0]["name"] == "search"
    assert events == [
        TextDelta(text="Hi"),
        ModelUsage(input_tokens=0, output_tokens=1, total_tokens=1),
        ModelCompleted(
            stop_reason="stop",
            provider_state={"content": [{"type": "text", "text": "Hi"}]},
        ),
    ]


async def test_client_maps_anthropic_auth_error_to_failed_event(monkeypatch: Any) -> None:
    class _AuthError(Exception):
        status_code = 401
        message = "invalid x-api-key"

    client = AnthropicClient(resolve_client_settings(resolved_config=_anthropic_binding()))

    def _raise() -> Any:
        raise _AuthError()

    monkeypatch.setattr(client, "_make_client", _raise)
    request = ModelRequest(messages=(ModelMessage(role="user", parts=(TextPart(text="hi"),)),))

    events = [event async for event in client.stream(request)]

    assert events == [ModelFailed(message="invalid x-api-key", kind="authentication")]
