from __future__ import annotations

import json
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

from google.genai import types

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
from kontext.llm.model_clients.gemini_client import (
    GeminiClient,
    build_gemini_config,
    build_gemini_contents,
    extract_gemini_usage,
    translate_gemini_stream,
)

from .test_factory import make_binding


def _gemini_binding():
    return make_binding(
        connection_kind="gemini",
        adapter_type="gemini_native",
        canonical_model_id="gemini/gemini-2.5-flash",
        provider_model_name="gemini-2.5-flash",
    )


def test_build_gemini_contents_maps_roles_tools_and_tool_results() -> None:
    request = ModelRequest(
        messages=(
            ModelMessage(role="user", parts=(TextPart(text="Find sales"),)),
            ModelMessage(
                role="assistant",
                parts=(
                    TextPart(text="Searching"),
                    ToolCallPart(
                        tool_call_id="call_1", tool_name="search", arguments={"q": "sales"}
                    ),
                ),
            ),
            ModelMessage(
                role="tool",
                parts=(
                    ToolResultPart(
                        tool_call_id="call_1", tool_name="search", content='{"rows": 2}'
                    ),
                    ToolResultPart(
                        tool_call_id="call_2",
                        tool_name="execute",
                        content="boom",
                        is_error=True,
                    ),
                ),
            ),
        ),
    )

    contents = build_gemini_contents(request)

    assert [content.role for content in contents] == ["user", "model", "user"]
    assert contents[0].parts is not None
    assert contents[0].parts[0].text == "Find sales"
    assert contents[1].parts is not None
    assert contents[1].parts[0].text == "Searching"
    function_call = contents[1].parts[1].function_call
    assert function_call is not None
    assert function_call.name == "search"
    assert function_call.id == "call_1"
    assert dict(function_call.args or {}) == {"q": "sales"}
    tool_parts = contents[2].parts
    assert tool_parts is not None
    assert tool_parts[0].function_response is not None
    assert tool_parts[0].function_response.name == "search"
    assert tool_parts[0].function_response.response == {"result": '{"rows": 2}'}
    assert tool_parts[1].function_response is not None
    assert tool_parts[1].function_response.response == {"error": "boom"}


def test_build_gemini_contents_replays_provider_state_parts() -> None:
    request = ModelRequest(
        messages=(
            ModelMessage(
                role="assistant",
                parts=(TextPart(text="ignored"),),
                provider_state={
                    "parts": [
                        {"function_call": {"id": "call_9", "name": "search", "args": {"q": "x"}}}
                    ]
                },
            ),
        ),
    )

    contents = build_gemini_contents(request)

    assert contents[0].role == "model"
    assert contents[0].parts is not None
    function_call = contents[0].parts[0].function_call
    assert function_call is not None
    assert function_call.id == "call_9"
    assert function_call.name == "search"


def test_build_gemini_config_sets_system_tokens_and_tools() -> None:
    settings = resolve_client_settings(resolved_config=_gemini_binding())
    schema = {"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]}
    request = ModelRequest(
        system="Be brief",
        messages=(),
        tools=(ModelToolSchema(name="search", description="Find", parameters=schema, strict=True),),
        max_tokens=321,
    )

    config = build_gemini_config(request, settings)

    assert config is not None
    assert config.system_instruction == "Be brief"
    assert config.max_output_tokens == 321
    assert config.tools is not None
    declarations = config.tools[0].function_declarations
    assert declarations is not None
    assert declarations[0].name == "search"
    assert declarations[0].description == "Find"
    assert declarations[0].parameters is not None


def test_build_gemini_config_uses_curated_default_max_tokens() -> None:
    settings = resolve_client_settings(resolved_config=_gemini_binding())

    config = build_gemini_config(ModelRequest(messages=()), settings)

    assert config is not None
    assert config.max_output_tokens == 65536


def test_build_gemini_config_returns_none_when_nothing_is_set() -> None:
    binding = make_binding(
        connection_kind="gemini",
        adapter_type="gemini_native",
        canonical_model_id="gemini/custom-model",
        provider_model_name="custom-model",
    )
    settings = resolve_client_settings(resolved_config=binding)

    assert build_gemini_config(ModelRequest(messages=()), settings) is None


def test_extract_gemini_usage_normalizes_and_omits_zero() -> None:
    metadata = SimpleNamespace(
        prompt_token_count=12,
        candidates_token_count=5,
        total_token_count=17,
        cached_content_token_count=2,
        thoughts_token_count=1,
    )

    assert extract_gemini_usage(metadata) == ModelUsage(
        input_tokens=12,
        output_tokens=5,
        total_tokens=17,
        cache_read_tokens=2,
        reasoning_tokens=1,
    )
    assert (
        extract_gemini_usage(SimpleNamespace(prompt_token_count=0, candidates_token_count=0))
        is None
    )


async def test_translate_gemini_stream_emits_text_reasoning_function_call_and_state() -> None:
    tool_part = types.Part(
        function_call=types.FunctionCall(id="call_1", name="search", args={"q": "x"}),
        thought_signature=b"sig",
    )
    response = SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        types.Part(text="Hel"),
                        types.Part(text="why", thought=True),
                        tool_part,
                    ]
                ),
                finish_reason=types.FinishReason.STOP,
            )
        ],
        usage_metadata=SimpleNamespace(
            prompt_token_count=12,
            candidates_token_count=5,
            total_token_count=17,
            cached_content_token_count=2,
            thoughts_token_count=1,
        ),
    )

    async def _stream() -> AsyncIterator[Any]:
        yield response

    events = [event async for event in translate_gemini_stream(_stream())]

    assert events == [
        TextDelta(text="Hel"),
        ReasoningDelta(text="why"),
        ToolCallCompleted(tool_call_id="call_1", tool_name="search", arguments={"q": "x"}),
        ModelUsage(
            input_tokens=12,
            output_tokens=5,
            total_tokens=17,
            cache_read_tokens=2,
            reasoning_tokens=1,
        ),
        ModelCompleted(
            stop_reason="tool_calls",
            provider_state=events[-1].provider_state  # type: ignore[union-attr]
            if isinstance(events[-1], ModelCompleted)
            else None,
        ),
    ]
    completed = events[-1]
    assert isinstance(completed, ModelCompleted)
    assert completed.stop_reason == "tool_calls"
    assert completed.provider_state is not None
    assert len(completed.provider_state["parts"]) == 3
    json.dumps(completed.provider_state)  # provider_state must be JSON-serializable


async def test_translate_gemini_stream_maps_finish_reasons() -> None:
    async def _single_chunk(finish_reason: types.FinishReason) -> AsyncIterator[Any]:
        yield SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(parts=[types.Part(text="x")]),
                    finish_reason=finish_reason,
                )
            ],
            usage_metadata=None,
        )

    length_events = [
        event
        async for event in translate_gemini_stream(_single_chunk(types.FinishReason.MAX_TOKENS))
    ]
    safety_events = [
        event async for event in translate_gemini_stream(_single_chunk(types.FinishReason.SAFETY))
    ]

    assert length_events[-1] == ModelCompleted(
        stop_reason="length", provider_state={"parts": [{"text": "x"}]}
    )
    assert safety_events[-1].stop_reason == "content_filter"  # type: ignore[union-attr]


async def test_gemini_client_reports_missing_api_key(monkeypatch: Any) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = GeminiClient(
        resolve_client_settings(resolved_config=_gemini_binding(), credentials={})
    )
    request = ModelRequest(messages=(ModelMessage(role="user", parts=(TextPart(text="hi"),)),))

    events = [event async for event in client.stream(request)]

    assert len(events) == 1
    failed = events[0]
    assert isinstance(failed, ModelFailed)
    assert failed.kind == "invalid_request"
    assert "API key" in failed.message


async def test_translate_gemini_stream_preserves_generated_tool_call_id_in_state() -> None:
    response = SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        types.Part(function_call=types.FunctionCall(name="search", args={"q": "x"}))
                    ]
                ),
                finish_reason=types.FinishReason.STOP,
            )
        ],
        usage_metadata=None,
    )

    async def _stream() -> AsyncIterator[Any]:
        yield response

    events = [event async for event in translate_gemini_stream(_stream())]
    tool_call = next(event for event in events if isinstance(event, ToolCallCompleted))
    completed = events[-1]
    assert isinstance(completed, ModelCompleted)
    assert completed.provider_state is not None
    dumped_call = completed.provider_state["parts"][0]["function_call"]
    assert dumped_call["id"] == tool_call.tool_call_id

    contents = build_gemini_contents(
        ModelRequest(
            messages=(
                ModelMessage(role="assistant", parts=(), provider_state=completed.provider_state),
            )
        )
    )
    assert contents[0].parts is not None
    replayed_call = contents[0].parts[0].function_call
    assert replayed_call is not None
    assert replayed_call.id == tool_call.tool_call_id


def test_build_gemini_config_sanitizes_real_world_json_schema_keywords() -> None:
    settings = resolve_client_settings(resolved_config=_gemini_binding())
    schema = {
        "type": "object",
        "properties": {
            "config": {
                "anyOf": [
                    {
                        "type": "object",
                        "properties": {"chartType": {"const": "line", "type": "string"}},
                        "required": ["chartType"],
                    },
                    {
                        "type": "object",
                        "properties": {"chartType": {"const": "bar", "type": "string"}},
                        "required": ["chartType"],
                    },
                ]
            },
            "data": {
                "type": "object",
                "propertyNames": {"type": "string"},
                "additionalProperties": {"type": "string"},
            },
        },
        "required": ["config", "data"],
    }
    request = ModelRequest(
        messages=(),
        tools=(ModelToolSchema(name="create_chart", description="Create", parameters=schema),),
    )

    config = build_gemini_config(request, settings)

    assert config is not None
    assert config.tools is not None
    declaration = config.tools[0].function_declarations
    assert declaration is not None
    parameters = declaration[0].parameters
    assert parameters is not None
    assert parameters.properties is not None
    config_schema = parameters.properties["config"]
    assert config_schema is not None
    assert config_schema.any_of is not None
    assert config_schema.any_of[0].properties is not None
    assert config_schema.any_of[0].properties["chartType"].enum == ["line"]
    data_schema = parameters.properties["data"]
    assert data_schema is not None
    assert data_schema.additional_properties == {"type": "string"}
