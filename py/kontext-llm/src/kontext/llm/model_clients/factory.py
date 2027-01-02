"""Select and construct a ``ModelClientProtocol`` from a resolved model binding."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from urllib.parse import urlsplit

from kontext.common.contracts import ResolvedModelConfig
from kontext.common.protocols import ModelClientProtocol
from kontext.schema import ModelReasoningEffort

from ..context_window import catalog_model_definition
from ..provider_definitions import (
    CONNECTION_KIND_TO_ADAPTER_TYPE,
    SUPPORTED_PROVIDERS,
    get_connection_adapter_type,
)
from ..provider_resolution import resolve_api_key, resolve_base_url
from .anthropic_client import create_anthropic_client
from .bedrock_client import create_bedrock_client
from .gemini_client import create_gemini_client
from .openai_compatible import create_openai_client
from .settings import ModelClientSettings

__all__ = [
    "ModelClientSettings",
    "create_model_client",
    "resolve_client_settings",
]

ModelClientFactory = Callable[[ModelClientSettings], ModelClientProtocol]

_ADAPTER_CLIENT_FACTORIES: dict[str, ModelClientFactory] = {
    "openai_native": create_openai_client,
    "azure_native": create_openai_client,
    "openai_compatible": create_openai_client,
    "ollama_native": create_openai_client,
    "anthropic_native": create_anthropic_client,
    "gemini_native": create_gemini_client,
    "google_vertex_native": create_gemini_client,
    "bedrock_native": create_bedrock_client,
}

_DECLARED_ADAPTERS = set(CONNECTION_KIND_TO_ADAPTER_TYPE.values())
if set(_ADAPTER_CLIENT_FACTORIES) != _DECLARED_ADAPTERS:
    raise RuntimeError(
        "Model client factory registry does not match provider definitions: "
        f"missing={sorted(_DECLARED_ADAPTERS - set(_ADAPTER_CLIENT_FACTORIES))}, "
        f"extra={sorted(set(_ADAPTER_CLIENT_FACTORIES) - _DECLARED_ADAPTERS)}"
    )


def _normalize_ollama_cloud_base_url(base_url: str | None) -> str | None:
    """Ollama Cloud exposes an OpenAI-compatible API at ``<host>/v1``."""
    base = (base_url or "https://ollama.com").rstrip("/")
    path = urlsplit(base).path
    if path in ("", "/"):
        return f"{base}/v1"
    return base


def resolve_client_settings(
    *,
    resolved_config: ResolvedModelConfig,
    credentials: Mapping[str, str] | None = None,
    reasoning_effort: ModelReasoningEffort | None = None,
) -> ModelClientSettings:
    """Resolve provider, runtime model id and transport for a binding."""
    from ..service import LanguageModelService

    provider = (resolved_config.connection_kind or "").lower()
    if not provider:
        raise ValueError(
            "The resolved model binding has no provider. Resolve a model selection "
            "or a complete application default before creating a model client."
        )
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(
            f"Unsupported provider '{provider}'. Supported: {', '.join(sorted(SUPPORTED_PROVIDERS))}"
        )

    adapter_type = get_connection_adapter_type(provider) or ""
    if not adapter_type:
        raise ValueError(f"Unable to resolve an adapter type for provider '{provider}'.")

    service = LanguageModelService()
    runtime_model_id = service.resolve_runtime_model_name(
        resolved_config.canonical_model_id, provider
    )
    if not runtime_model_id:
        raise ValueError(
            "The resolved model binding has no model id. Resolve a model selection "
            "or a complete application default before creating a model client."
        )

    base_url = resolve_base_url(provider, resolved_config)
    if provider == "ollama_cloud":
        base_url = _normalize_ollama_cloud_base_url(base_url)

    model_definition = catalog_model_definition(resolved_config)
    runtime_credentials = dict(credentials or {})
    return ModelClientSettings(
        adapter_type=adapter_type,
        provider=provider,
        model_id=runtime_model_id,
        base_url=base_url,
        api_key=resolve_api_key(provider, runtime_credentials),
        reasoning_effort=(
            reasoning_effort if reasoning_effort is not None else resolved_config.reasoning_effort
        ),
        default_max_tokens=model_definition.max_tokens if model_definition else None,
        resolved_config=resolved_config,
        credentials=runtime_credentials,
    )


def create_model_client(
    *,
    resolved_config: ResolvedModelConfig,
    credentials: Mapping[str, str] | None = None,
    reasoning_effort: ModelReasoningEffort | None = None,
) -> ModelClientProtocol:
    """Build the provider client for a resolved model binding."""
    settings = resolve_client_settings(
        resolved_config=resolved_config,
        credentials=credentials,
        reasoning_effort=reasoning_effort,
    )
    factory = _ADAPTER_CLIENT_FACTORIES.get(settings.adapter_type)
    if factory is None:
        raise ValueError(
            f"Unsupported model adapter type '{settings.adapter_type}'. "
            f"Supported: {', '.join(sorted(_ADAPTER_CLIENT_FACTORIES))}"
        )
    return factory(settings)
