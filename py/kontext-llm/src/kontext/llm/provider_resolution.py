"""Harness-neutral model/provider resolution helpers.

This module owns the environment/credential lookups and reasoning-kwarg
translation needed to build a provider client from a ``ResolvedModelConfig``.
It deliberately contains no provider SDK imports: concrete model clients are
constructed in ``kontext.llm.model_clients``.

Provider metadata (adapter, default model id, env var names) comes from
``resources/models/model-provider-definitions.json`` via
:mod:`.provider_definitions`; this module adds no parallel tables of its own.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from kontext.common.contracts import ResolvedModelConfig
from kontext.common.utils.enum_utils import enum_value

from .provider_definitions import (
    get_api_base_env_var,
    get_api_key_env_var,
    get_default_endpoint_base_url,
)

if TYPE_CHECKING:
    from kontext.schema import ModelReasoningEffort


def normalize_reasoning_kwargs(
    provider: str,
    reasoning_effort: ModelReasoningEffort | None,
) -> dict[str, str]:
    """Translate a neutral reasoning effort into provider-specific kwargs."""
    effort_value = enum_value(reasoning_effort)
    if effort_value is None:
        return {}

    if provider in {"lm_studio", "ollama", "openai", "openai_compatible", "openrouter"}:
        return {"reasoning_effort": effort_value}
    if provider == "gemini":
        # Gemini thinking controls are model-specific. Our shared service always
        # supplies a default reasoning effort, so avoid translating that generic
        # default into Gemini's provider-specific thinking_level by default.
        return {}
    return {}


def resolve_base_url(provider: str, resolved_config: ResolvedModelConfig) -> str | None:
    """Resolve an API base URL from the binding, env, or provider definition."""
    if resolved_config.endpoint_base_url:
        return resolved_config.endpoint_base_url
    env_var = get_api_base_env_var(provider)
    if env_var:
        env_value = os.getenv(env_var)
        if env_value:
            return env_value
    return get_default_endpoint_base_url(provider)


def resolve_api_key(
    provider: str,
    credentials: dict[str, str],
) -> str | None:
    """Resolve an API key from runtime credentials or env."""
    if credentials.get("apiKey"):
        return credentials["apiKey"]
    env_var = get_api_key_env_var(provider)
    if env_var:
        env_value = os.getenv(env_var)
        if env_value:
            return env_value
    return None
