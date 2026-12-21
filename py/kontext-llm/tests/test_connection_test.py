from __future__ import annotations

import httpx

from kontext.llm import test_model_connection as probe_model_connection
from kontext.schema import (
    ModelAdapterType,
    ModelConnection,
    ModelConnectionKind,
    ModelConnectionProviderConfig,
    ModelConnectionSourceType,
)


def _connection(
    kind: ModelConnectionKind,
    *,
    endpoint: str | None = None,
    model_id: str = "openai/gpt-4o-mini",
    api_version: str | None = None,
) -> ModelConnection:
    provider_config = None
    if endpoint or api_version:
        provider_config = ModelConnectionProviderConfig(
            endpoint_base_url=endpoint,
            api_version=api_version,
        )
    return ModelConnection(
        source_type=ModelConnectionSourceType.USERMANAGED,
        adapter_type=ModelAdapterType.OPENAICOMPATIBLE,
        connection_kind=kind,
        canonical_model_id=model_id,
        display_name="Test connection",
        enabled=True,
        provider_config=provider_config,
    )


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_openai_connection_reports_valid_with_bearer_token() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": []})

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(ModelConnectionKind.OPENAI, endpoint="https://api.example.com/v1"),
            {"apiKey": "sk-secret"},
            client=client,
        )

    assert result.status == "valid"
    assert result.message == "Connection verified."
    assert str(seen[0].url) == "https://api.example.com/v1/models"
    assert seen[0].headers["authorization"] == "Bearer sk-secret"


async def test_rejected_credentials_map_to_invalid() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized"})

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(ModelConnectionKind.OPENAI, endpoint="https://api.example.com/v1"),
            {"apiKey": "sk-wrong"},
            client=client,
        )

    assert result.status == "invalid"
    assert "rejected the credentials" in (result.message or "")


async def test_missing_route_reports_the_host_not_the_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(ModelConnectionKind.LMSTUDIO, endpoint="http://localhost:1234/v1"),
            {},
            client=client,
        )

    assert result.status == "invalid"
    assert "localhost" in (result.message or "")
    assert "Check the base URL" in (result.message or "")


async def test_rate_limited_provider_is_pending() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(ModelConnectionKind.OPENAI, endpoint="https://api.example.com/v1"),
            {"apiKey": "sk-secret"},
            client=client,
        )

    assert result.status == "pending"
    assert "Try again" in (result.message or "")


async def test_timeout_reports_invalid_without_raising() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(ModelConnectionKind.OLLAMA, endpoint="http://localhost:11434/v1"),
            {},
            client=client,
        )

    assert result.status == "invalid"
    assert "did not respond in time" in (result.message or "")


async def test_anthropic_uses_native_headers() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": []})

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(ModelConnectionKind.ANTHROPIC, model_id="anthropic/claude-sonnet-4-5"),
            {"apiKey": "sk-ant-secret"},
            client=client,
        )

    assert result.status == "valid"
    assert str(seen[0].url) == "https://api.anthropic.com/v1/models"
    assert seen[0].headers["x-api-key"] == "sk-ant-secret"
    assert "anthropic-version" in seen[0].headers


async def test_azure_uses_api_key_header_and_version() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": []})

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(
                ModelConnectionKind.AZUREOPENAI,
                endpoint="https://contoso.openai.azure.com",
                api_version="2025-01-01",
            ),
            {"apiKey": "azure-key"},
            client=client,
        )

    assert result.status == "valid"
    assert str(seen[0].url).endswith("/openai/models?api-version=2025-01-01")
    assert seen[0].headers["api-key"] == "azure-key"


async def test_bedrock_is_pending_because_signing_cannot_be_probed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("Bedrock must not make an HTTP request")

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(
                ModelConnectionKind.BEDROCK, model_id="bedrock/anthropic.claude-3-5-sonnet"
            ),
            {"accessKeyId": "AKIA", "secretAccessKey": "secret"},
            client=client,
        )

    assert result.status == "pending"
    assert "Bedrock" in (result.message or "")


async def test_platform_connection_is_managed() -> None:
    result = await probe_model_connection(_connection(ModelConnectionKind.PLATFORM), {})

    assert result.status == "valid"
    assert result.message == "Managed by Kontext."


async def test_ollama_cloud_without_key_is_pending() -> None:
    result = await probe_model_connection(_connection(ModelConnectionKind.OLLAMACLOUD), {})

    assert result.status == "pending"
    assert "more configuration" in (result.message or "")


async def test_ollama_cloud_uses_balance_endpoint_with_bearer_key() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"balance": 1})

    async with _client(handler) as client:
        result = await probe_model_connection(
            _connection(ModelConnectionKind.OLLAMACLOUD),
            {"apiKey": "ollama-key"},
            client=client,
        )

    assert result.status == "valid"
    assert seen[0].method == "GET"
    assert str(seen[0].url) == "https://ollama.com/api/balance"
    assert seen[0].headers["authorization"] == "Bearer ollama-key"
