"""Live connectivity checks for user-managed model connections.

The persisted ``validation_state`` only says whether the stored configuration
is structurally complete. This module answers the other question: can Kontext
actually reach the provider with the stored credentials? It performs one cheap
authenticated request against the provider's model-list endpoint and maps the
outcome to a :class:`ModelValidationState`.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from kontext.common.utils.enum_utils import enum_value
from kontext.schema import ModelConnection, ModelValidationState

from .provider_definitions import get_default_endpoint_base_url

TIMEOUT_SECONDS = 8.0
ANTHROPIC_VERSION = "2023-06-01"
AZURE_DEFAULT_API_VERSION = "2024-10-21"
GOOGLE_GENERATIVE_LANGUAGE_BASE = "https://generativelanguage.googleapis.com"

_OPENAI_COMPATIBLE_KINDS = frozenset(
    {
        "openai",
        "openai_compatible",
        "openrouter",
        "deepseek",
        "mistral",
        "lm_studio",
        "ollama",
    }
)

# Providers whose credentials cannot be checked with a single HTTP request.
_MANUAL_CHECK_KINDS = {
    "bedrock": "Amazon Bedrock signing can't be checked from here. Save the connection and ask a question to verify it.",
    "google_vertex": "Google Vertex AI credentials can't be checked from here. Save the connection and ask a question to verify it.",
}


@dataclass(frozen=True)
class ModelConnectionTestResult:
    status: ModelValidationState
    message: str | None = None


@dataclass(frozen=True)
class _ProbeRequest:
    method: str
    url: str
    headers: dict[str, str]
    json: dict[str, object] | None = None


def _resolve_endpoint(connection: ModelConnection, kind: str) -> str | None:
    configured = connection.endpoint_base_url or (
        connection.provider_config.endpoint_base_url if connection.provider_config else None
    )
    endpoint = configured or get_default_endpoint_base_url(kind)
    return endpoint.rstrip("/") if endpoint else None


def _request_for(
    connection: ModelConnection,
    credentials: dict[str, str],
) -> _ProbeRequest | None:
    """Return the probe request, or ``None`` when no probe applies."""
    kind = enum_value(connection.connection_kind) or ""
    api_key = (credentials.get("apiKey") or "").strip()
    endpoint = _resolve_endpoint(connection, kind)

    if kind == "ollama_cloud":
        if not endpoint or not api_key:
            return None
        # Ollama Cloud's native API authenticates /api/balance; this checks
        # reachability and credentials without generating a completion.
        return _ProbeRequest(
            method="GET",
            url=f"{endpoint}/api/balance",
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )

    if kind in _OPENAI_COMPATIBLE_KINDS:
        if not endpoint:
            return None
        headers = {"Accept": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return _ProbeRequest(
            method="GET",
            url=f"{endpoint}/models",
            headers=headers,
        )

    if kind == "anthropic":
        if not api_key:
            return None
        return _ProbeRequest(
            method="GET",
            url="https://api.anthropic.com/v1/models",
            headers={
                "Accept": "application/json",
                "x-api-key": api_key,
                "anthropic-version": ANTHROPIC_VERSION,
            },
        )

    if kind == "gemini":
        if not api_key:
            return None
        return _ProbeRequest(
            method="GET",
            url=f"{GOOGLE_GENERATIVE_LANGUAGE_BASE}/v1beta/models",
            headers={"Accept": "application/json", "x-goog-api-key": api_key},
        )

    if kind == "azure_openai":
        if not endpoint or not api_key:
            return None
        api_version = (
            connection.provider_config.api_version if connection.provider_config else None
        ) or AZURE_DEFAULT_API_VERSION
        return _ProbeRequest(
            method="GET",
            url=f"{endpoint}/openai/models?api-version={api_version}",
            headers={"Accept": "application/json", "api-key": api_key},
        )

    return None


def _host_label(url: str) -> str:
    host = urlparse(url).hostname
    return host or "the configured endpoint"


def _status_for_response(response: httpx.Response, url: str) -> ModelConnectionTestResult:
    if response.is_success:
        return ModelConnectionTestResult(ModelValidationState.VALID, "Connection verified.")

    if response.status_code in (401, 403):
        return ModelConnectionTestResult(
            ModelValidationState.INVALID,
            "The provider rejected the credentials. Check the API key and try again.",
        )

    if response.status_code == 404:
        return ModelConnectionTestResult(
            ModelValidationState.INVALID,
            f"The endpoint at {_host_label(url)} returned 404. Check the base URL.",
        )

    if response.status_code == 429 or response.status_code >= 500:
        return ModelConnectionTestResult(
            ModelValidationState.PENDING,
            "The provider is busy or temporarily unavailable. Try again in a moment.",
        )

    return ModelConnectionTestResult(
        ModelValidationState.INVALID,
        f"The provider returned HTTP {response.status_code}.",
    )


async def test_model_connection(
    connection: ModelConnection,
    credentials: dict[str, str],
    *,
    client: httpx.AsyncClient | None = None,
) -> ModelConnectionTestResult:
    """Probe a model connection and report whether it is usable."""
    kind = enum_value(connection.connection_kind) or ""

    if kind == "platform":
        return ModelConnectionTestResult(ModelValidationState.VALID, "Managed by Kontext.")

    manual_message = _MANUAL_CHECK_KINDS.get(kind)
    if manual_message:
        return ModelConnectionTestResult(ModelValidationState.PENDING, manual_message)

    request = _request_for(connection, credentials)
    if request is None:
        return ModelConnectionTestResult(
            ModelValidationState.PENDING,
            "This connection needs more configuration before it can be checked.",
        )

    url = request.url
    owns_client = client is None
    http_client = client or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)
    try:
        response = await http_client.request(
            request.method,
            request.url,
            headers=request.headers,
            json=request.json,
        )
        return _status_for_response(response, url)
    except httpx.TimeoutException:
        return ModelConnectionTestResult(
            ModelValidationState.INVALID,
            f"{_host_label(url)} did not respond in time. Check the endpoint and network access.",
        )
    except httpx.HTTPError as exc:
        return ModelConnectionTestResult(
            ModelValidationState.INVALID,
            f"Could not reach {_host_label(url)}: {exc.__class__.__name__}.",
        )
    except Exception as exc:  # pragma: no cover - unexpected client failure
        return ModelConnectionTestResult(
            ModelValidationState.UNKNOWN,
            f"The connection could not be tested: {exc.__class__.__name__}.",
        )
    finally:
        if owns_client and not http_client.is_closed:
            await http_client.aclose()
