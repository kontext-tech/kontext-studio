from __future__ import annotations

from collections.abc import Mapping

import pytest

from kontext.common.contracts import ResolvedModelConfig
from kontext.llm import (
    register_local_model_store,
    reset_model_resolution_hooks,
    resolve_default_model_selection,
    resolve_model_selection,
    resolve_runtime_credentials,
)
from kontext.llm.model_clients import resolve_client_settings
from kontext.schema import (
    ModelConnection,
    ModelConnectionKind,
    ModelConnectionProviderConfig,
    ModelConnectionSourceType,
)


class _FakeModelStore:
    def __init__(
        self,
        connections: dict[str, ModelConnection] | None = None,
        *,
        default_id: str | None = None,
        credentials: Mapping[str, dict[str, str]] | None = None,
    ) -> None:
        self._connections = connections or {}
        self._default_id = default_id
        self._credentials = credentials or {}

    def get_model_connection(self, connection_id: str) -> ModelConnection | None:
        return self._connections.get(connection_id)

    def get_default_model_connection(self) -> ModelConnection | None:
        if self._default_id is None:
            return None
        return self._connections.get(self._default_id)

    def resolve_model_connection_credentials(self, connection_id: str) -> dict[str, str]:
        return dict(self._credentials.get(connection_id, {}))


@pytest.fixture(autouse=True)
def _reset_store():
    reset_model_resolution_hooks()
    yield
    reset_model_resolution_hooks()


def _connection(
    connection_id: str,
    *,
    connection_kind: ModelConnectionKind = ModelConnectionKind.LMSTUDIO,
    canonical_model_id: str = "qwen/qwen3.8-27b",
    display_name: str = "Qwen3.8 27B",
    endpoint_base_url: str | None = "http://localhost:1234/v1",
    context_window: int | None = None,
) -> ModelConnection:
    provider_config = (
        ModelConnectionProviderConfig(endpoint_base_url=endpoint_base_url)
        if endpoint_base_url
        else None
    )
    return ModelConnection(
        id=connection_id,
        source_type=ModelConnectionSourceType.USERMANAGED,
        connection_kind=connection_kind,
        canonical_model_id=canonical_model_id,
        display_name=display_name,
        provider_config=provider_config,
        context_window=context_window,
    )


def test_custom_model_connection_resolves_to_runtime_binding() -> None:
    connection = _connection("00000000-0000-0000-0000-000000000001")
    register_local_model_store(
        _FakeModelStore({"00000000-0000-0000-0000-000000000001": connection})
    )

    binding = resolve_model_selection("00000000-0000-0000-0000-000000000001")
    settings = resolve_client_settings(resolved_config=binding)

    assert binding.selection_id == "00000000-0000-0000-0000-000000000001"
    assert binding.canonical_model_id == "qwen/qwen3.8-27b"
    assert binding.connection_kind == "lm_studio"
    assert binding.endpoint_base_url == "http://localhost:1234/v1"
    assert "provider_model_name" not in binding.model_dump()
    assert "adapter_type" not in binding.model_dump()
    assert settings.adapter_type == "openai_compatible"
    assert settings.model_id == "qwen/qwen3.8-27b"


def test_curated_model_uses_provider_alias_for_runtime_name() -> None:
    connection = _connection(
        "00000000-0000-0000-0000-000000000002",
        connection_kind=ModelConnectionKind.OLLAMA,
        canonical_model_id="google/gemma-4-26b-a4b",
        display_name="Gemma on Ollama",
        endpoint_base_url="http://localhost:11434/v1",
    )
    register_local_model_store(
        _FakeModelStore({"00000000-0000-0000-0000-000000000002": connection})
    )

    binding = resolve_model_selection("00000000-0000-0000-0000-000000000002")
    settings = resolve_client_settings(resolved_config=binding)

    assert settings.model_id == "gemma4:26b-a4b"


def test_connection_binding_carries_context_window_override() -> None:
    connection = _connection("00000000-0000-0000-0000-000000000001", context_window=8192)
    register_local_model_store(
        _FakeModelStore({"00000000-0000-0000-0000-000000000001": connection})
    )

    binding = resolve_model_selection("00000000-0000-0000-0000-000000000001")

    assert binding.context_window == 8192


def test_connection_without_model_id_raises_a_clear_error() -> None:
    connection = _connection(
        "00000000-0000-0000-0000-000000000003",
        canonical_model_id="   ",
        display_name="Broken model",
    )
    register_local_model_store(
        _FakeModelStore({"00000000-0000-0000-0000-000000000003": connection})
    )

    with pytest.raises(ValueError, match="Broken model"):
        resolve_model_selection("00000000-0000-0000-0000-000000000003")


def test_missing_connection_raises_lookup_error() -> None:
    register_local_model_store(_FakeModelStore())

    with pytest.raises(LookupError, match="00000000-0000-0000-0000-000000000006"):
        resolve_model_selection("00000000-0000-0000-0000-000000000006")


def test_missing_store_raises_lookup_error() -> None:
    with pytest.raises(LookupError, match="No local model store"):
        resolve_model_selection("00000000-0000-0000-0000-000000000007")


def test_default_selection_prefers_the_default_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    default_connection = _connection(
        "00000000-0000-0000-0000-000000000004", display_name="Default model"
    )
    register_local_model_store(
        _FakeModelStore(
            {"00000000-0000-0000-0000-000000000004": default_connection},
            default_id="00000000-0000-0000-0000-000000000004",
        )
    )

    binding = resolve_default_model_selection()

    assert binding.selection_id == "00000000-0000-0000-0000-000000000004"
    assert binding.canonical_model_id == "qwen/qwen3.8-27b"


def test_default_selection_falls_back_to_env_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    register_local_model_store(_FakeModelStore())

    binding = resolve_default_model_selection()

    assert binding.selection_id is None
    assert binding.source_type == "app_default"
    assert binding.connection_kind == "openai"
    assert binding.canonical_model_id == "openai/gpt-4o-mini"


def test_runtime_credentials_resolve_by_selection_id() -> None:
    connection = _connection("00000000-0000-0000-0000-000000000005")
    register_local_model_store(
        _FakeModelStore(
            {"00000000-0000-0000-0000-000000000005": connection},
            credentials={"00000000-0000-0000-0000-000000000005": {"apiKey": "secret"}},
        )
    )
    binding = resolve_model_selection("00000000-0000-0000-0000-000000000005")

    assert resolve_runtime_credentials(binding) == {"apiKey": "secret"}


def test_app_default_binding_has_no_credentials() -> None:
    binding = ResolvedModelConfig(
        selection_id=None,
        canonical_model_id="qwen/qwen3.8-27b",
        source_type="app_default",
        connection_kind="lm_studio",
        display_name="LM Studio",
    )

    assert resolve_runtime_credentials(binding) == {}
