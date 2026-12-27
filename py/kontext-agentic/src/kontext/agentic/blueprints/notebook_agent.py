"""
Notebook Agent blueprint for Kontext Agentic.

Builds a harness-neutral :class:`AgentSpec` for notebook operations. No
framework-specific code lives here.

Selective composition is flag-based (`allow_python`, `allow_charts`). Chart
and Python block-mutation tools share the notebook editor/lock and therefore
stay on `NotebookTools`; notebook Python execution is composed separately as
`NotebookPythonTools` because it does not touch the notebook editor.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from kontext.agent import AgentDescriptor, AgentKind, AgentSpec, FrameworkToolkit
from kontext.common.constants import AgentTaskProfile
from kontext.common.python_execution.policy import whitelisted_modules

from ..tools.kontext_toolkit import ToolkitScope
from ..tools.notebook_tool import NotebookTools
from ..tools.python_tool import NotebookPythonTools
from ..utils import AgentConfigBuilder
from ..utils.project_helpers import generate_project_summary
from .instructions import (
    build_role_instructions,
    delegated_specialist_line,
    managed_python_environment_line,
    notebook_scope_line,
)

if TYPE_CHECKING:
    from ..adapters import AgentCreationContext

logger = logging.getLogger(__name__)


NOTEBOOK_AGENT_DESCRIPTOR = AgentDescriptor(
    id=AgentKind.NOTEBOOK,
    name="Notebook Agent",
    icon="NotebookOutlined",
    description=("Expert assistant for creating and managing computational notebooks."),
)


async def build_notebook_spec(
    context: AgentCreationContext, *, allow_python: bool = False, allow_charts: bool = True
) -> AgentSpec:
    """Build the neutral notebook agent specification.

    ``allow_python`` exposes python-block mutation/persistence tools, the
    notebook Python execution toolkit, and the Python workflow; ``allow_charts``
    exposes chart-creation tools and the chart workflow guidance.
    """
    project = context.project
    project_id = project.id
    runtime_provider = context.runtime_provider
    config = context.config
    agent_config = (
        AgentConfigBuilder.with_task_profile(
            config,
            runtime_provider=runtime_provider,
            task_profile=AgentTaskProfile.PYTHON_PLANNING,
            reasoning_effort=context.model.binding.reasoning_effort,
        )
        if allow_python
        else config
    )

    scope = ToolkitScope.from_context(context)
    # Shared by block mutation and execution so concurrent tool calls cannot
    # load/mutate/save the same notebook document at the same time.
    editor_lock = asyncio.Lock()
    notebook_tool = NotebookTools(
        scope=scope,
        allow_python_blocks=allow_python,
        allow_python_execution_persistence=allow_python,
        allow_charts=allow_charts,
        editor_lock=editor_lock,
    )
    tool_list: list[FrameworkToolkit] = [notebook_tool]
    if allow_python:
        # Execution is composed as its own toolkit: the notebook agent runs the
        # blocks it owns without gaining the standalone agent's session-scoped
        # Python execution or notebook structure tools.
        tool_list.append(NotebookPythonTools(scope=scope, editor_lock=editor_lock))

    logger.info(f"Using pre-loaded project context for {project_id}")
    project_context_summary = generate_project_summary(project)

    python_workflow: list[str] = []
    default_role = (
        "Create and update notebook artifacts (.notebook) with narrative, data tables, "
        "and embedded charts."
    )
    if allow_python:
        allowed_libraries = ", ".join(sorted(whitelisted_modules()))
        default_role = (
            "Create and update notebook artifacts (.notebook) with narrative, data tables, "
            "embedded charts, and executed Python analysis blocks."
        )
        python_workflow = [
            "Use Python blocks only when the task needs computation, modeling, or custom analysis; a notebook with narrative, linked data tables, and charts is complete without them.",
            'Python blocks must run from a fresh kernel: include their own imports and load inputs with `await kontext.load_data(...)` from SQL/data table blocks in the notebook. Prefer the block alias (e.g. "df_1"); `data_id` values also work.',
            "Create or update a Python block, then run it with `execute_python_code(notebook_id, block_id)` before finishing; a block without execution state is not complete.",
            "`notebook_id` defaults when one notebook is linked to the chat; pass it explicitly when more than one is linked.",
            "Use `edit_python_code` for corrections, then rerun. `kontext.list_data_sources()` shows loadable aliases and data IDs.",
            f"Supported libraries: {allowed_libraries}",
            managed_python_environment_line(),
        ]

    charts_workflow: list[str] = []
    if allow_charts:
        charts_workflow = [
            "Prefer notebook-local charts unless the user asks for a standalone chart; use `import_chart` to reuse an existing `chart_id`.",
            "Update an existing notebook chart in place with `edit_chart_block(notebook_id, block_id, config)` instead of delete-and-re-add.",
            "Chart tools render the linked data table as-is without aggregating. For grouped or aggregated visuals, link the aggregated SQL `data_table_id` rather than adding Python blocks to compute it.",
        ]

    instructions = build_role_instructions(
        intro=f"You are Kontext, a Notebook Specialist for project `{project_id}`.",
        context_summary=project_context_summary,
        owned_actions=[
            "Create and update notebook structure, prose, and data table blocks that reference `data_table_id` values.",
            *(
                ["Create notebook-local charts or import existing `chart_id` artifacts."]
                if allow_charts
                else []
            ),
            *(
                ["Create, execute, and maintain notebook Python blocks and their execution state."]
                if allow_python
                else []
            ),
        ],
        workflow=[
            delegated_specialist_line(),
            notebook_scope_line(),
            "Keep notebooks sized to the request; prefer updating an existing `notebook_id` over creating duplicates.",
            "Use `get_notebook_outline` to inspect structure, then `get_block`/`get_blocks` only for relevant blocks.",
            "Use `add_data_table` so tables store a `data_ref` instead of copied rows. Prefer in-place edits (`edit_block`, `edit_list_block`) because block IDs and Python execution state are identity-bearing.",
            *charts_workflow,
            *python_workflow,
        ],
        hard_stops=[
            "Notebook Agent owns the notebook end-to-end, including running its Python blocks; do not route notebook block execution back to the coordinator or Python Agent.",
            "Do not use session-scoped Python in place of notebook deliverable blocks, or paste preview rows when a `data_table_id` is available.",
            "Do not treat notebook Python as final until it carries execution state.",
        ],
        response_contract=[
            "Confirm the `notebook_id` you created or updated.",
            *(
                ["Confirm each Python block's execution state when Python blocks are present."]
                if allow_python
                else []
            ),
        ],
    )

    logger.info(f"Notebook agent spec built successfully for project {project_id}")
    return AgentSpec(
        descriptor=NOTEBOOK_AGENT_DESCRIPTOR,
        instructions=instructions,
        role=default_role,
        tools=tuple(tool_list),
        config=agent_config,
    )
