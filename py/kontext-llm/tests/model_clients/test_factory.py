from __future__ import annotations

import pytest

from kontext.common.contracts import ResolvedModelConfig
from kontext.llm import create_model_client, resolve_context_window
from kontext.llm.model_clients import resolve_client_settings
from kontext.llm.model_clients.anthropic_client import AnthropicClient
from kontext.llm.model_clients.bedrock_client import BedrockClient
from kontext.llm.model_clients.gemini_client import GeminiClient
from kontext.llm.model_clients.openai_compatible import OpenAIClient
from kontext.schema import ModelReasoningEffort


def make_binding(
    *,
    connection_kind: str = "openai",
    adapter_type: str = "openai_native",
    canonical_model_id: str = "openai/gpt-4o-mini",
    provider_model_name: str | None = "gpt-4o-mini",
    endpoint_base_url: str | None = None,
    reasoning_effort: ModelReasoningEffort | None = None,
    api_version: str | None = None,
    region: str | None = None,
    project_id: str | None = None,
    location: str | None = None,
    context_window: int | None = None,
) -> ResolvedModelConfig:
    return ResolvedModelConfig(
        selection_id=None,
        canonical_model_id=canonical_model_id,
        source_type="app_default",
        adapter_type=adapter_type,
        connection_kind=connection_kind,
        display_name=connection_kind,
        provider_model_name=provider_model_name,
        endpoint_base_url=endpoint_base_url,
        reasoning_effort=reasoning_effort,
        api_version=api_version,
        region=region,
        project_id=project_id,
        location=location,
        context_window=context_window,
    )


@pytest.mark.parametrize(
    ("connection_kind", "adapter_type", "canonical", "provider_model", "expected"),
    [
        ("openai", "openai_native", "openai/gpt-4o-mini", "gpt-4o-mini", OpenAIClient),
        ("azure_openai", "azure_native", "azure_openai/gpt-5.4-mini", "gpt-5.4-mini", OpenAIClient),
        ("deepseek", "openai_compatible", "deepseek/deepseek-chat", "deepseek-chat", OpenAIClient),
        ("ollama_cloud", "ollama_native", "ollama_cloud/gpt-oss:120b", "gpt-4o-mini", OpenAIClient),
        (
            "anthropic",
            "anthropic_native",
            "anthropic/claude-3-5-sonnet-latest",
            "claude-3-5-sonnet-latest",
            AnthropicClient,
        ),
        ("gemini", "gemini_native", "gemini/gemini-2.5-flash", "gemini-2.5-flash", GeminiClient),
        (
            "google_vertex",
            "google_vertex_native",
            "gemini/gemini-2.5-flash",
            "gemini-2.5-flash",
            GeminiClient,
        ),
        (
            "bedrock",
            "bedrock_native",
            "bedrock/amazon.nova-2-lite-v1:0",
            "amazon.nova-2-lite-v1:0",
            BedrockClient,
        ),
    ],
)
def test_factory_selects_client_by_adapter_type(
    connection_kind: str,
    adapter_type: str,
    canonical: str,
    provider_model: str,
    expected: type,
) -> None:
    binding = make_binding(
        connection_kind=connection_kind,
        adapter_type=adapter_type,
        canonical_model_id=canonical,
        provider_model_name=provider_model,
    )

    client = create_model_client(resolved_config=binding)

    assert isinstance(client, expected)


def test_ollama_cloud_gets_v1_openai_compatible_base_url() -> None:
    binding = make_binding(
        connection_kind="ollama_cloud",
        adapter_type="ollama_native",
        canonical_model_id="ollama_cloud/gpt-oss:120b",
        provider_model_name="gpt-oss:120b",
    )

    settings = resolve_client_settings(resolved_config=binding)

    assert settings.base_url == "https://ollama.com/v1"


def test_ollama_cloud_custom_base_url_path_is_preserved() -> None:
    binding = make_binding(
        connection_kind="ollama_cloud",
        adapter_type="ollama_native",
        canonical_model_id="ollama_cloud/gpt-oss:120b",
        provider_model_name="gpt-oss:120b",
        endpoint_base_url="https://example.test/v1",
    )

    settings = resolve_client_settings(resolved_config=binding)

    assert settings.base_url == "https://example.test/v1"


def test_runtime_model_id_prefers_catalog_provider_alias() -> None:
    binding = make_binding(
        connection_kind="ollama",
        adapter_type="openai_compatible",
        canonical_model_id="google/gemma-4-26b-a4b",
        provider_model_name="google/gemma-4-26b-a4b",
    )

    settings = resolve_client_settings(resolved_config=binding)

    assert settings.provider == "ollama"
    assert settings.model_id == "gemma4:26b-a4b"
    assert settings.base_url == "http://localhost:11434/v1"
    assert settings.default_max_tokens == 8192


def test_credentials_and_reasoning_effort_are_resolved() -> None:
    binding = make_binding(reasoning_effort=ModelReasoningEffort.HIGH)

    settings = resolve_client_settings(
        resolved_config=binding,
        credentials={"apiKey": "secret-key"},
    )

    assert settings.api_key == "secret-key"
    assert settings.reasoning_effort is ModelReasoningEffort.HIGH
    assert settings.adapter_type == "openai_native"


def test_explicit_reasoning_effort_overrides_binding_default() -> None:
    binding = make_binding(reasoning_effort=ModelReasoningEffort.HIGH)

    settings = resolve_client_settings(
        resolved_config=binding,
        reasoning_effort=ModelReasoningEffort.LOW,
    )

    assert settings.reasoning_effort is ModelReasoningEffort.LOW


def test_unsupported_provider_raises() -> None:
    binding = make_binding(
        connection_kind="not-a-provider",
        adapter_type="openai_native",
        canonical_model_id="not-a-provider/model",
        provider_model_name="model",
    )

    with pytest.raises(ValueError, match="Unsupported provider"):
        resolve_client_settings(resolved_config=binding)


def test_unsupported_adapter_type_raises() -> None:
    binding = make_binding(adapter_type="mystery_native")

    with pytest.raises(ValueError, match="Unsupported model adapter type"):
        create_model_client(resolved_config=binding)


def test_binding_without_model_id_raises() -> None:
    binding = make_binding(canonical_model_id="", provider_model_name=None)

    with pytest.raises(ValueError, match="has no model id"):
        resolve_client_settings(resolved_config=binding)


def test_resolve_context_window_uses_curated_catalog() -> None:
    binding = make_binding(
        connection_kind="gemini",
        adapter_type="gemini_native",
        canonical_model_id="gemini/gemini-2.5-flash",
        provider_model_name="gemini-2.5-flash",
    )

    assert resolve_context_window(binding) == 1048576


def test_resolve_context_window_uses_connection_override() -> None:
    binding = make_binding(
        connection_kind="gemini",
        adapter_type="gemini_native",
        canonical_model_id="gemini/gemini-2.5-flash",
        provider_model_name="gemini-2.5-flash",
        context_window=32768,
    )

    assert resolve_context_window(binding) == 32768


def test_resolve_context_window_unknown_model_returns_none() -> None:
    binding = make_binding(
        connection_kind="openai_compatible",
        adapter_type="openai_compatible",
        canonical_model_id="custom/custom-model",
        provider_model_name="custom-model",
        endpoint_base_url="http://localhost:8000/v1",
    )

    assert resolve_context_window(binding) is None


def test_resolve_context_window_unknown_model_uses_override() -> None:
    binding = make_binding(
        connection_kind="lm_studio",
        adapter_type="openai_compatible",
        canonical_model_id="custom/local-model",
        provider_model_name="local-model",
        endpoint_base_url="http://localhost:1234/v1",
        context_window=8192,
    )

    assert resolve_context_window(binding) == 8192


def test_factory_covers_every_declared_adapter_type() -> None:
    from kontext.common.utils.enum_utils import enum_value
    from kontext.llm.model_clients import factory
    from kontext.llm.provider_definitions import ADAPTER_DEFAULT_PROVIDER

    declared = {enum_value(adapter) for adapter in ADAPTER_DEFAULT_PROVIDER if enum_value(adapter)}
    assert set(factory._ADAPTER_CLIENT_FACTORIES) == declared
