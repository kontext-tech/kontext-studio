"""Application composition: coordinator blueprint + runtime creation.

The chat entrypoint always builds the coordinator :class:`AgentSpec` (whose
members are the specialist specs). This module builds that spec and constructs
the in-repo :class:`~kontext.agentic.core.runtime.AgentRuntime` with the
provider ``ModelClientProtocol`` resolved from the run's model binding.
"""

from __future__ import annotations

from kontext.agentic.blueprints import build_coordinator_spec
from kontext.agentic.core import AgentCreationContext
from kontext.agentic.core.runtime import AgentRuntime
from kontext.llm import create_model_client

__all__ = [
    "AgentCreationContext",
    "create_agentic_system",
]


async def create_agentic_system(*, context: AgentCreationContext) -> AgentRuntime:
    """Create the coordinator agent runtime for the application."""
    spec = await build_coordinator_spec(context)
    model_client = create_model_client(
        resolved_config=context.model.binding,
        credentials=context.model.credentials,
        reasoning_effort=context.config.reasoning_effort,
    )
    return AgentRuntime(spec=spec, context=context, model_client=model_client)
