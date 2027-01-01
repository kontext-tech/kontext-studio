"""Model selection resolution for executable model connections.

This module resolves a model *selection* to a secret-safe runtime binding. It
is deliberately free of deployment concerns: local-store access is supplied
through the port in :mod:`.model_connection_store`, so this package never imports
``kontext-account`` or ``kontext-runtime``.
"""

from __future__ import annotations

import os

from kontext.common.constants import ModelEnvVars
from kontext.common.contracts import ResolvedModelConfig
from kontext.common.utils.enum_utils import enum_value
from kontext.schema import ModelConnection

from .model_connection_store import get_local_model_store
from .provider_definitions import resolve_default_model_id
from .service import LanguageModelService


def _build_resolved_config(
    connection: ModelConnection,
    *,
    selection_id: str | None = None,
) -> ResolvedModelConfig:
    service = LanguageModelService()
    raw_canonical_model_id = connection.canonical_model_id.strip()
    canonical_model_id = (
        service.normalize_model_id(raw_canonical_model_id) or raw_canonical_model_id
    )
    if not canonical_model_id:
        raise ValueError(
            f"Model connection '{connection.display_name}' has no model id. "
            "Set a canonical model id on the connection."
        )
    provider_config = connection.provider_config
    credential_refs = connection.credential_refs
    resolved_selection_id = selection_id if selection_id is not None else connection.id
    return ResolvedModelConfig(
        selection_id=resolved_selection_id,
        canonical_model_id=canonical_model_id,
        source_type=enum_value(connection.source_type) or "user_managed",
        connection_kind=enum_value(connection.connection_kind) or "",
        display_name=connection.display_name,
        endpoint_base_url=provider_config.endpoint_base_url if provider_config else None,
        secret_ref=credential_refs.api_key_ref if credential_refs else None,
        region=provider_config.region if provider_config else None,
        project_id=provider_config.project_id if provider_config else None,
        location=provider_config.location if provider_config else None,
        api_version=provider_config.api_version if provider_config else None,
        reasoning_effort=connection.reasoning_effort,
        context_window=connection.context_window,
    )


def resolve_model_selection(selection_id: str) -> ResolvedModelConfig:
    """Resolve a model selection to a secret-safe runtime binding.

    Kontext runs local-first, so selection is resolved from the locally
    registered model-connection store (supplied by composition via
    :mod:`.model_connection_store`).
    """
    local_store = get_local_model_store()
    if local_store is None:
        raise LookupError(
            "No local model store is registered. Call "
            "kontext.runtime.model_connection_store.configure_model_resolution() at startup."
        )

    connection = local_store.get_model_connection(selection_id)
    if connection is None:
        raise LookupError(f"Model connection '{selection_id}' was not found.")
    return _build_resolved_config(connection, selection_id=selection_id)


def resolve_default_model_selection() -> ResolvedModelConfig:
    """Resolve the application-default model binding.

    Precedence: the connection marked default, then the environment app-default
    (``MODEL_PROVIDER`` and its model env var or provider default model id).
    """
    local_store = get_local_model_store()
    if local_store is not None:
        default_connection = local_store.get_default_model_connection()
        if default_connection is not None:
            return _build_resolved_config(default_connection)

    provider = (os.getenv(ModelEnvVars.MODEL_PROVIDER) or "lm_studio").lower()
    service = LanguageModelService()
    model_id = resolve_default_model_id(provider)
    canonical_model_id = service.normalize_model_id(model_id) or model_id
    return ResolvedModelConfig(
        selection_id=None,
        canonical_model_id=canonical_model_id,
        source_type="app_default",
        connection_kind=provider,
        display_name=provider,
    )


def resolve_runtime_credentials(
    resolved_config: ResolvedModelConfig,
) -> dict[str, str]:
    """Resolve raw secret values for local runtime execution when available."""
    if not resolved_config.selection_id:
        # The app-default binding has no persisted connection record.
        return {}
    local_store = get_local_model_store()
    if local_store is None:
        return {}
    return local_store.resolve_model_connection_credentials(resolved_config.selection_id)
