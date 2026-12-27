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
from kontext.schema import ChatMessage

from .history import apply_sub_agent_traces, sub_agent_traces_from_harness_state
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

    def enrich_session_messages(
        self, state_json: str, messages: list[ChatMessage]
    ) -> list[ChatMessage] | None:
        """Attach recovered sub-agent traces to a persisted message snapshot."""
        traces = sub_agent_traces_from_harness_state(state_json)
        if not traces:
            return None
        enriched = apply_sub_agent_traces(messages, traces)
        return enriched if enriched != messages else None


register_framework_adapter(AgnoAgentFrameworkAdapter(), make_default=True)
