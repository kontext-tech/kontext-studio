"""
Python Agent blueprint for Kontext Agentic.

Builds a harness-neutral :class:`AgentSpec` for Python code generation,
validation, and managed execution. No framework-specific code lives here.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from kontext.agent import AgentDescriptor, AgentKind, AgentSpec
from kontext.common.constants import AgentTaskProfile
from kontext.common.python_execution.policy import whitelisted_modules

from ..tools.catalog_tool import CatalogTools
from ..tools.kontext_toolkit import ToolkitScope
from ..tools.python_tool import PythonTools
from ..tools.sql_tool import SqlTools
from ..utils import AgentConfigBuilder
from ..utils.project_helpers import generate_project_summary
from .instructions import (
    build_role_instructions,
    catalog_discovery_line,
    catalog_reliability_line,
    clarify_after_discovery_line,
    delegated_specialist_line,
    managed_python_environment_line,
    reusable_handoff_line,
)

if TYPE_CHECKING:
    from ..adapters import AgentCreationContext

logger = logging.getLogger(__name__)


PYTHON_AGENT_DESCRIPTOR = AgentDescriptor(
    id=AgentKind.PYTHON,
    name="Python Agent",
    icon="CodeOutlined",
    description=(
        "Machine learning engineer and Python expert specialized in code "
        "generation, validation, and managed execution."
    ),
)


async def build_python_spec(
    context: AgentCreationContext, *, include_sql_tools: bool = True
) -> AgentSpec:
    """Build the neutral Python agent specification."""
    project = context.project
    project_id = project.id
    runtime_provider = context.runtime_provider
    config = context.config
    agent_config = AgentConfigBuilder.with_task_profile(
        config,
        runtime_provider=runtime_provider,
        task_profile=AgentTaskProfile.PYTHON_PLANNING,
        reasoning_effort=context.model.binding.reasoning_effort,
    )

    scope = ToolkitScope.from_context(context)
    catalog_tool = CatalogTools(scope=scope)
    sql_tool = SqlTools(scope=scope) if include_sql_tools else None
    python_tool = PythonTools(scope=scope, include_notebook_execution=False)

    can_search_catalog = runtime_provider.get_catalog_index_service() is not None
    discovery_line = catalog_discovery_line(has_catalog_search=can_search_catalog)
    reliability_line = catalog_reliability_line(has_catalog_search=can_search_catalog)

    logger.info(f"Using pre-loaded project context for {project_id}")
    project_context_summary = generate_project_summary(project)
    allowed_libraries = ", ".join(sorted(whitelisted_modules()))
    default_sample_limit = config.default_sample_limit
    workflow = [
        delegated_specialist_line(),
        "Discover data sources before coding; use the simplest discovery or SQL tool that answers the question.",
        discovery_line,
    ]
    if include_sql_tools:
        workflow.extend(
            [
                f"Use SQL tools for grounded retrieval and validation; keep exploratory queries small (e.g. `{default_sample_limit}` rows).",
                "Persist executed SQL results when downstream work needs a reusable `data_table_id`.",
            ]
        )
    else:
        workflow.extend(
            [
                "Use existing `data_table_id` values from SQL Agent or session state; do not rerun SQL when a suitable `data_table_id` already exists.",
                "Treat SQL Agent results as the source of truth for data inputs.",
            ]
        )
    workflow.extend(
        [
            "For standalone analysis, execute the final code in managed Python and return the referenced `data_table_id` and `execution_run_id`.",
            "Use session-scoped execution for exploratory or standalone analysis; Notebook Agent owns notebook blocks and their execution.",
            (
                "Code intended for a notebook must run from a fresh kernel: include imports, load inputs with "
                '`await kontext.load_data("<data_id_or_block_alias>")`, and avoid session-only helpers. '
                "Every referenced table must exist as a notebook data source first."
            ),
            '`kontext` helpers are available in the sandbox: `kontext.list_data_sources()` lists loadable aliases/data IDs; `await kontext.execute_sql("SELECT ...")` runs transient read-only SQL in session scripts; `kontext.save_table(df, "name")` returns `{"dataTableId": ...}` for a durable deliverable table. Do not save scratch frames.',
            "Fix validation or execution errors and rerun until the code succeeds.",
            f"Supported libraries: {allowed_libraries}",
            managed_python_environment_line(),
            reliability_line,
        ]
    )

    instructions = build_role_instructions(
        intro=f"Python analysis specialist for project `{project_id}`.",
        context_summary=project_context_summary,
        owned_actions=[
            "Discover data sources and execute managed Python against explicit `data_table_id` inputs.",
            "Return grounded conclusions with referenced `data_table_id` and `execution_run_id`.",
        ],
        workflow=workflow,
        hard_stops=[
            "Notebook Agent owns notebook creation, block structure, and block execution; do not create, edit, delete, or run notebook blocks.",
            "Python execution is serialized per session; run scripts in sequence or combine them, never in parallel.",
            "Use catalog tools instead of `SHOW`, `DESCRIBE`, or `information_schema` when catalog discovery is available.",
            "Do not use session-only helpers or hidden session state in code intended for a notebook.",
            "Never rebuild SQL results from preview literals or paste preview rows into deliverables.",
            reusable_handoff_line(),
        ],
        response_contract=[
            "Return `execution_run_id` and the referenced `data_table_id` / block IDs when execution succeeds; for notebook-bound code, return the code and loaded data IDs.",
            "Summarize conclusions using executed outputs and tool-grounded data only.",
            clarify_after_discovery_line(),
        ],
    )

    tool_list = [catalog_tool, python_tool]
    if sql_tool is not None:
        tool_list.insert(1, sql_tool)

    logger.info(f"Python agent spec built successfully for project {project_id}")
    return AgentSpec(
        descriptor=PYTHON_AGENT_DESCRIPTOR,
        instructions=instructions,
        role=(
            "Draft, validate, and execute standalone Python analysis; keep code portable "
            "when it is intended for a Notebook Agent deliverable, use SQL-grounded data "
            "references, and iterate until clean."
        ),
        tools=tuple(tool_list),
        config=agent_config,
    )
