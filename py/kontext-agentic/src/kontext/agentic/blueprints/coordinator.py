"""
Coordinator agent blueprint for Kontext Agentic.

Builds an :class:`AgentSpec` whose ``members`` are the specialist agent specs
(SQL, Chart, Notebook, Python). The runtime delegates to them through its
explicit delegation tool.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from kontext.agentic.core import (
    AgentDescriptor,
    AgentKind,
    AgentSpec,
    create_kontext_session_state,
)

from ..tools.kontext_toolkit import ToolkitScope
from ..tools.project_tool import ProjectTools
from ..utils.project_helpers import generate_sql_scope_summary
from .chart_agent import build_chart_spec
from .instructions import (
    batch_tool_calls_line,
    build_role_instructions,
    clarify_after_discovery_line,
    complex_analysis_routing_line,
    configured_connection_hard_stop_line,
    configured_connection_workflow_line,
    inline_fast_path_line,
    no_manual_workaround_line,
    notebook_scope_line,
    reusable_handoff_line,
    verify_claims_line,
)
from .notebook_agent import build_notebook_spec
from .python_agent import build_python_spec
from .sql_agent import build_sql_spec

if TYPE_CHECKING:
    from ..core.context import AgentCreationContext

logger = logging.getLogger(__name__)


COORDINATOR_AGENT_DESCRIPTOR = AgentDescriptor(
    id=AgentKind.COORDINATOR,
    name="Data Coordinator",
    icon="SparklesOutlined",
    description=(
        "A coordinating agent that delegates to specialist agents (SQL, Chart, Notebook, Python) "
        "to solve complex multi-step data problems."
    ),
)


async def build_coordinator_spec(context: AgentCreationContext) -> AgentSpec:
    """Build the neutral coordinator spec with specialist member specs."""
    project = context.project
    project_id = project.id
    logger.info(f"Initializing specialist agent specs for coordinator in project {project_id}")

    # Member roles are owned by each blueprint's default.
    sql_spec = await build_sql_spec(context)
    chart_spec = await build_chart_spec(context)
    notebook_spec = await build_notebook_spec(context, allow_python=True)
    python_spec = await build_python_spec(context, include_sql_tools=False)

    logger.info(f"Using pre-loaded project context for {project_id}")
    project_context_summary = generate_sql_scope_summary(
        project,
        query_session_id=context.query_session_id,
        catalog_connection_id=context.catalog_connection_id,
        default_namespace=context.default_namespace,
        default_entity_id=context.default_entity_id,
        engine_type=context.engine_type,
    )

    project_tool = ProjectTools(scope=ToolkitScope.from_context(context))
    owned_actions = [
        "Delegate data work to SQL Agent, charts to Chart Agent, notebooks and their Python blocks to Notebook Agent, and standalone Python analysis to Python Agent.",
    ]
    workflow_steps = [
        "Write each delegated task self-contained and concise (goal, relevant IDs/columns, constraints, expected result); members see only the task and shared session state.",
        "Delegate one step at a time and verify returned artifact IDs or execution state before continuing. If a tool fails the same way across different inputs, stop and report it instead of re-publishing artifacts or trying workarounds.",
        batch_tool_calls_line(),
        configured_connection_workflow_line(),
        "For charts or notebooks that need data, get an executed reusable `data_table_id` from SQL Agent first; chart tools cannot aggregate.",
        "Ask SQL Agent for one reusable deliverable table; keep validation numbers in its report rather than requesting saved validation tables.",
        complex_analysis_routing_line(),
        inline_fast_path_line(),
        notebook_scope_line(),
        "Route attached-file table work to SQL Agent using the attached-data mapping.",
        "Ask the user only when discovery leaves genuine ambiguity, and reuse existing durable artifacts when they satisfy the request.",
        reusable_handoff_line(),
    ]
    hard_stops = [
        "Stay in the coordinator role: delegate specialist work and never invent data.",
        configured_connection_hard_stop_line(),
        "If a notebook has Python blocks, require their executed state before concluding.",
        no_manual_workaround_line(),
        verify_claims_line(),
    ]

    instructions = build_role_instructions(
        intro=f"Coordinate specialists to deliver the requested output for project `{project_id}`.",
        context_summary=project_context_summary,
        attached_data_summary=context.attached_data_summary,
        owned_actions=owned_actions,
        workflow=workflow_steps,
        hard_stops=hard_stops,
        response_contract=[
            "Report delivered artifacts, their IDs, and a concise answer grounded in specialist results.",
            "For notebooks with Python blocks, include the `notebook_id` and executed block outputs.",
            clarify_after_discovery_line(),
        ],
    )

    coordinator_session_state = create_kontext_session_state(context.attached_data_sources)
    tools = (project_tool,)

    logger.info(f"Coordinator agent spec built successfully for project {project_id}")
    return AgentSpec(
        descriptor=COORDINATOR_AGENT_DESCRIPTOR,
        instructions=instructions,
        role="Coordinator: decide the deliverable and delegate to specialists (SQL/Chart/Notebook/Python).",
        tools=tools,
        members=(sql_spec, chart_spec, notebook_spec, python_spec),
        session_state=coordinator_session_state,
        add_session_state_to_context=True,
        config=context.config,
    )
