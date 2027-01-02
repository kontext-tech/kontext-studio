"""
Chart Agent blueprint for Kontext Agentic.

Builds a :class:`AgentSpec` for data visualization.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from kontext.agentic.core import AgentDescriptor, AgentKind, AgentSpec

from ..tools.chart_tools import ChartTools
from ..tools.kontext_toolkit import ToolkitScope
from ..utils.project_helpers import generate_project_summary
from .instructions import (
    build_role_instructions,
    clarify_after_discovery_line,
    delegated_specialist_line,
    no_manual_workaround_line,
    verify_claims_line,
)

if TYPE_CHECKING:
    from ..core.context import AgentCreationContext

logger = logging.getLogger(__name__)


CHART_AGENT_DESCRIPTOR = AgentDescriptor(
    id=AgentKind.CHART,
    name="Chart Agent",
    icon="ChartNoAxesCombinedOutlined",
    description=(
        "Visualization expert specialized in transforming raw complex data into insightful, interactive charts."
    ),
)


async def build_chart_spec(context: AgentCreationContext) -> AgentSpec:
    """Build the neutral chart agent specification."""
    project = context.project
    project_id = project.id
    logger.info(f"Using pre-loaded project context for {project_id}")
    project_context_summary = generate_project_summary(project)

    chart_tools = ChartTools(scope=ToolkitScope.from_context(context))

    instructions = build_role_instructions(
        intro=f"Visualization specialist for project `{project_id}`.",
        context_summary=project_context_summary,
        owned_actions=[
            "Create and update chart artifacts from a provided data handle.",
        ],
        workflow=[
            delegated_specialist_line(),
            "Use the provided `data_table_id` or session-resolvable handle; validate requested fields against the schema before charting.",
            "Prefer updating an existing chart for small changes because it preserves the `chart_id`. Updating cannot change a chart's data source: create a new chart when the data table changes.",
            "Prefer tool defaults for optional presentation parameters: leave them unset unless the user asks for a specific layout or the data clearly requires it.",
            "Charts render data as-is without aggregating. For an aggregated result without a suitable handle, ask the coordinator for an executed SQL result.",
            "Report tool errors verbatim and retry at most once with a corrected argument; if the same error persists, stop and report it.",
        ],
        hard_stops=[
            no_manual_workaround_line(
                task="run SQL, export CSV, or persist query results",
                capability="the coordinator can obtain reusable results through SQL Agent",
            ),
            verify_claims_line(),
            "Do not invent field names, data values, or schema details.",
        ],
        response_contract=[
            "Return the created or updated `chart_id` and the fields used.",
            clarify_after_discovery_line(),
        ],
    )

    tools = (chart_tools,)

    logger.info(f"Chart agent spec built successfully for project {project_id}")
    return AgentSpec(
        descriptor=CHART_AGENT_DESCRIPTOR,
        instructions=instructions,
        role=(
            "Create and update chart artifacts (.chart) from a provided reusable `data_table_id` or "
            "session-resolvable data handle; validate columns before charting."
        ),
        tools=tools,
        config=context.config,
    )
