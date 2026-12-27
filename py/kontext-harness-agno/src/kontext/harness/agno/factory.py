"""Agno framework harness registration.

The Agno harness materializes a neutral :class:`AgentSpec` into Agno ``Agent``s
(a coordinator plus delegated member Agents). Modules in this package are the
only runtime modules permitted to import Agno.
"""

from __future__ import annotations

from kontext.agent import (
    AgentSpec,
    BaseAgenticSystem,
)
from kontext.agent.harness import (
    AgentCreationContext,
    AgentFrameworkAdapter,
    SessionUsageSnapshot,
    register_framework_adapter,
)

from .materialize import materialize_agno_system
from .usage import usage_snapshot_from_harness_state


class AgnoAgentFrameworkAdapter(AgentFrameworkAdapter):
    """Framework harness that constructs Agno-backed agentic systems."""

    name = "agno"

    def loggers(self) -> tuple[str, ...]:
        return ("agno",)

    async def create_agentic_system(
        self,
        *,
        spec: AgentSpec,
        context: AgentCreationContext,
    ) -> BaseAgenticSystem:
        return materialize_agno_system(spec, context)

    def extract_session_usage(self, state_json: str) -> SessionUsageSnapshot | None:
        """Recover token usage from a persisted Agno session blob."""
        return usage_snapshot_from_harness_state(state_json)


register_framework_adapter(AgnoAgentFrameworkAdapter(), make_default=True)
