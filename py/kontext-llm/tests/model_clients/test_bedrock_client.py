from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from kontext.common.contracts import (
    ModelCompleted,
    ModelFailed,
    ModelMessage,
    ModelRequest,
    ModelToolSchema,
    ModelUsage,
    ReasoningDelta,
    TextDelta,
    TextPart,
    ToolCallCompleted,
    ToolCallPart,
    ToolResultPart,
)
from kontext.llm.model_clients import resolve_client_settings
from kontext.llm.model_clients.bedrock_client import (
    BedrockClient,
    BedrockStreamTranslator,
    build_bedrock_messages,
    build_bedrock_request_kwargs,
)

from .test_factory import make_binding


def _bedrock_binding():
    return make_binding(
        connection_kind="bedrock",
        adapter_type="bedrock_native",
        canonical_model_id="bedrock/amazon.nova-2-lite-v1:0",
        provider_model_name="amazon.nova-2-lite-v1:0",
    )


def test_build_bedrock_messages_maps_roles_tools_and_results() -> None:
    request = ModelRequest(
        messages=(
            ModelMessage(role="user", parts=(TextPart(text="Find sales"),)),
            ModelMessage(
                role="assistant",
                parts=(
                    TextPart(text="Searching"),
                    ToolCallPart(tool_call_id="toolu_1", tool_name="search", arguments={"q": "x"}),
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
                        content="boom",
                        is_error=True,
                    ),
                ),
            ),
        ),
    )

    messages = build_bedrock_messages(request)

    assert messages[0] == {"role": "user", "content": [{"text": "Find sales"}]}
    assert messages[1] == {
        "role": "assistant",
        "content": [
            {"text": "Searching"},
            {"toolUse": {"toolUseId": "toolu_1", "name": "search", "input": {"q": "x"}}},
        ],
    }
    assert messages[2] == {
        "role": "user",
        "content": [
            {"toolResult": {"toolUseId": "toolu_1", "content": [{"text": '{"rows": 2}'}]}},
            {
                "toolResult": {
                    "toolUseId": "toolu_2",
                    "content": [{"text": "boom"}],
                    "status": "error",
                }
            },
        ],
    }


def test_build_bedrock_request_kwargs_includes_system_tools_and_inference_config() -> None:
    settings = resolve_client_settings(resolved_config=_bedrock_binding())
    schema = {"type": "object", "properties": {"q": {"type": "string"}}}
    request = ModelRequest(
        system="Be brief",
        messages=(ModelMessage(role="user", parts=(TextPart(text="Hi"),)),),
        tools=(ModelToolSchema(name="search", description="Find", parameters=schema),),
        max_tokens=256,
    )

    kwargs = build_bedrock_request_kwargs(settings, request)

    assert kwargs["modelId"] == "amazon.nova-2-lite-v1:0"
    assert kwargs["system"] == [{"text": "Be brief"}]
    assert kwargs["toolConfig"]["tools"][0]["toolSpec"] == {
        "name": "search",
        "description": "Find",
        "inputSchema": {"json": schema},
    }
    assert kwargs["inferenceConfig"] == {"maxTokens": 256}


def test_bedrock_stream_translator_maps_converse_events() -> None:
    translator = BedrockStreamTranslator()
    events: list[Any] = []
    raw_events: list[dict[str, Any]] = [
        {"messageStart": {"role": "assistant"}},
        {
            "contentBlockStart": {
                "contentBlockIndex": 0,
                "start": {"toolUse": {"toolUseId": "toolu_1", "name": "search"}},
            }
        },
        {
            "contentBlockDelta": {
                "contentBlockIndex": 0,
                "delta": {"toolUse": {"input": '{"q":'}},
            }
        },
        {
            "contentBlockDelta": {
                "contentBlockIndex": 0,
                "delta": {"toolUse": {"input": '"x"}'}},
            }
        },
        {"contentBlockStop": {"contentBlockIndex": 0}},
        {"contentBlockDelta": {"contentBlockIndex": 1, "delta": {"text": "Hello"}}},
        {
            "contentBlockDelta": {
                "contentBlockIndex": 1,
                "delta": {"reasoningContent": {"text": "plan"}},
            }
        },
        {"contentBlockStop": {"contentBlockIndex": 1}},
        {"messageStop": {"stopReason": "tool_use"}},
        {
            "metadata": {
                "usage": {
                    "inputTokens": 10,
                    "outputTokens": 5,
                    "totalTokens": 15,
                    "cacheReadInputTokens": 3,
                }
            }
        },
    ]
    for raw in raw_events:
        events.extend(translator.feed(raw))
    events.extend(translator.finish())

    assert events == [
        ToolCallCompleted(tool_call_id="toolu_1", tool_name="search", arguments={"q": "x"}),
        TextDelta(text="Hello"),
        ReasoningDelta(text="plan"),
        ModelUsage(
            input_tokens=10,
            output_tokens=5,
            total_tokens=15,
            cache_read_tokens=3,
        ),
        ModelCompleted(stop_reason="tool_calls"),
    ]


class _FakeBotoClient:
    def __init__(self, events: list[dict[str, Any]], captured: list[dict[str, Any]]) -> None:
        self._events = events
        self._captured = captured

    def converse_stream(self, **kwargs: Any) -> dict[str, Any]:
        self._captured.append(kwargs)
        return {"stream": self._iter_events()}

    def _iter_events(self) -> Iterator[dict[str, Any]]:
        yield from self._events


class _FailingBotoClient:
    def converse_stream(self, **kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("The model's maximum context length is 1000 tokens")


async def test_bedrock_client_streams_events_from_thread_bridge(monkeypatch: Any) -> None:
    captured: list[dict[str, Any]] = []
    raw_events = [
        {"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": "Hi"}}},
        {"contentBlockStop": {"contentBlockIndex": 0}},
        {"messageStop": {"stopReason": "end_turn"}},
    ]
    client = BedrockClient(resolve_client_settings(resolved_config=_bedrock_binding()))
    monkeypatch.setattr(
        client,
        "_make_client",
        lambda: _FakeBotoClient(raw_events, captured),
    )
    request = ModelRequest(messages=(ModelMessage(role="user", parts=(TextPart(text="Hello"),)),))

    events = [event async for event in client.stream(request)]

    assert captured[0]["modelId"] == "amazon.nova-2-lite-v1:0"
    assert events == [
        TextDelta(text="Hi"),
        ModelCompleted(stop_reason="stop"),
    ]


async def test_bedrock_client_maps_provider_errors_to_failed_event(monkeypatch: Any) -> None:
    client = BedrockClient(resolve_client_settings(resolved_config=_bedrock_binding()))
    monkeypatch.setattr(client, "_make_client", lambda: _FailingBotoClient())
    request = ModelRequest(messages=(ModelMessage(role="user", parts=(TextPart(text="Hello"),)),))

    events = [event async for event in client.stream(request)]

    assert len(events) == 1
    failed = events[0]
    assert isinstance(failed, ModelFailed)
    assert failed.kind == "context_overflow"
    assert "maximum context length" in failed.message
