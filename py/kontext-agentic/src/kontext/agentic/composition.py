"""Application composition: static agent blueprints + runtime creation.

Blueprints map an :class:`AgentKind` to a declarative :class:`AgentSpec`
(instructions and tools). This module resolves the blueprint for the requested
kind, builds the spec, and constructs the in-repo
:class:`~kontext.agentic.core.runtime.AgentRuntime` with the provider
``ModelClient`` resolved from the run's model binding.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from kontext.agentic.blueprints import (
    build_chart_spec,
    build_coordinator_spec,
    build_notebook_spec,
    build_python_spec,
    build_sql_spec,
)
from kontext.agentic.core import (
    AgentCreationContext,
    AgentKind,
    AgentSpec,
    normalize_agent_kind,
)
from kontext.agentic.core.runtime import AgentRuntime
from kontext.llm import create_model_client

__all__ = [
    "AgentBlueprint",
    "AgentCreationContext",
    "create_agentic_system",
    "get_agent_blueprint",
]

AgentBlueprint = Callable[[AgentCreationContext], Awaitable[AgentSpec]]

_BLUEPRINTS: dict[AgentKind, AgentBlueprint] = {
    AgentKind.COORDINATOR: build_coordinator_spec,
    AgentKind.SQL: build_sql_spec,
    AgentKind.CHART: build_chart_spec,
    AgentKind.NOTEBOOK: build_notebook_spec,
    AgentKind.PYTHON: build_python_spec,
}


def get_agent_blueprint(kind: AgentKind | str | None) -> AgentBlueprint:
    """Return the blueprint builder for an agent kind."""
    normalized = normalize_agent_kind(kind)
    blueprint = _BLUEPRINTS.get(normalized)
    if blueprint is None:
        raise LookupError(f"No agent blueprint registered for kind: {normalized!r}")
    return blueprint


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
