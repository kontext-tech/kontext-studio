"""Application composition: agent blueprints + runtime creation.

Blueprints map an :class:`~kontext.agentic.core.AgentKind` to a declarative
:class:`~kontext.agentic.core.AgentSpec` (instructions and tools). This module
resolves the blueprint for the requested kind, builds the spec, and constructs
the in-repo :class:`~kontext.agentic.core.runtime.AgentRuntime` with the provider
``ModelClient`` resolved from the run's model binding.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from importlib import import_module

from kontext.agentic.core import AgentKind, AgentSpec, normalize_agent_kind
from kontext.agentic.core.runtime import AgentCreationContext, AgentRuntime
from kontext.llm import create_model_client

__all__ = [
    "AgentBlueprint",
    "AgentCreationContext",
    "create_agentic_system",
    "get_agent_blueprint",
    "register_agent_blueprint",
]

logger = logging.getLogger(__name__)

AgentBlueprint = Callable[[AgentCreationContext], Awaitable[AgentSpec]]

_BLUEPRINTS: dict[AgentKind, AgentBlueprint] = {}


def register_agent_blueprint(kind: AgentKind | str, blueprint: AgentBlueprint) -> None:
    """Register a blueprint that builds an :class:`AgentSpec` for a kind."""

    _BLUEPRINTS[normalize_agent_kind(kind)] = blueprint


_BLUEPRINTS_LOADED = False


def _ensure_blueprints_loaded() -> None:
    global _BLUEPRINTS_LOADED
    if not _BLUEPRINTS_LOADED:
        _BLUEPRINTS_LOADED = True
        import_module("kontext.agentic.blueprints")


def get_agent_blueprint(kind: AgentKind | str | None) -> AgentBlueprint:
    """Return the registered blueprint for an agent kind."""

    _ensure_blueprints_loaded()
    normalized = normalize_agent_kind(kind)
    try:
        return _BLUEPRINTS[normalized]
    except KeyError as exc:
        raise LookupError(f"No agent blueprint registered for kind: {normalized!r}") from exc


async def create_agentic_system(
    *,
    context: AgentCreationContext,
    agent_type: AgentKind | str | None = None,
) -> AgentRuntime:
    """Create the agent runtime for the requested blueprint kind."""
    blueprint = get_agent_blueprint(agent_type)
    spec = await blueprint(context)
    model_client = create_model_client(
        resolved_config=context.model.binding,
        credentials=context.model.credentials,
        reasoning_effort=context.config.reasoning_effort,
    )
    return AgentRuntime(spec=spec, context=context, model_client=model_client)
