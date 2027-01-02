"""
SQL Agent blueprint for Kontext Agentic.

This module builds a :class:`AgentSpec` for SQL query writing,
execution, and result analysis. The agent runtime materializes the spec into
the concrete agent.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from kontext.agentic.core import AgentDescriptor, AgentKind, AgentSpec, create_kontext_session_state
from kontext.common.query.session_compatibility import parse_query_engine_type
from kontext.schema import QueryEngineType

from ..tools.catalog_tools import CatalogTools
from ..tools.knowledge_tools import KnowledgeTools
from ..tools.kontext_toolkit import ToolkitScope
from ..tools.sql_tools import SqlTools
from ..utils.project_helpers import generate_data_sources_summary
from .instructions import (
    build_role_instructions,
    catalog_discovery_line,
    catalog_reliability_line,
    clarify_after_discovery_line,
    data_source_hard_stop_line,
    data_source_workflow_line,
    delegated_specialist_line,
    knowledge_grounding_line,
    no_manual_workaround_line,
)

if TYPE_CHECKING:
    from ..core.context import AgentCreationContext

logger = logging.getLogger(__name__)


def resolve_sql_dialect(engine_type: QueryEngineType | str | None, default_dialect: str) -> str:
    """Map a query engine type to its SQL dialect, falling back to the default."""
    resolved_engine = parse_query_engine_type(engine_type)
    if resolved_engine is QueryEngineType.ORACLE:
        return "Oracle SQL"
    if resolved_engine is QueryEngineType.SQLSERVER:
        return "T-SQL"
    return default_dialect


SQL_AGENT_DESCRIPTOR = AgentDescriptor(
    id=AgentKind.SQL,
    name="SQL Agent",
    icon="DatabaseZapOutlined",
    description=(
        "Expert query assistant focused on precise SQL generation and rigorous data analysis."
    ),
)


async def build_sql_spec(context: AgentCreationContext) -> AgentSpec:
    """Build the neutral SQL agent specification."""
    project = context.project
    project_id = project.id

    can_search_catalog = context.runtime_provider.get_catalog_index_service() is not None
    discovery_line = catalog_discovery_line(has_catalog_search=can_search_catalog)
    reliability_line = catalog_reliability_line(has_catalog_search=can_search_catalog)

    scope = ToolkitScope.from_context(context)
    config = context.config
    default_sample_limit = config.default_sample_limit
    sql_dialect = config.sql_dialect
    native_sources = [
        (scope.alias, resolve_sql_dialect(scope.engine_type, sql_dialect))
        for scope in (context.data_sources or [])
        if scope.is_native_pushdown
    ]
    dialect_guidance = (
        " Native pushdown sources use their own dialect: "
        + ", ".join(f"`{alias}` ({dialect})" for alias, dialect in native_sources)
        + "."
        if native_sources
        else ""
    )

    catalog_tools = CatalogTools(scope=scope)
    sql_tools = SqlTools(scope=scope, default_sample_limit=default_sample_limit)
    knowledge_tools = KnowledgeTools(scope=scope)

    logger.info(f"Using pre-loaded project context for {project_id}")

    instructions = build_role_instructions(
        intro=(
            f"Expert SQL analyst for project `{project_id}` using {sql_dialect}.{dialect_guidance}"
        ),
        context_summary=generate_data_sources_summary(
            project,
            data_sources=context.data_sources,
            working_tables_summary=context.working_tables_summary,
        ),
        attached_data_summary=context.attached_data_summary,
        owned_actions=[
            "Discover catalog tables and columns, then write and execute read-only SQL.",
            "Return grounded answers with reusable `data_table_id` handles when results feed other agents.",
        ],
        workflow=[
            delegated_specialist_line(),
            data_source_workflow_line(),
            discovery_line,
            knowledge_grounding_line(),
            "Use the attached-data mapping first when the user refers to an attached file, and infer likely tables for business concepts through discovery before asking the user.",
            f"Use `sample_records` (e.g. `{default_sample_limit}` rows) to inspect rows and `execute_sql` for queries.",
            "SQL results are reusable working tables in the session workspace; they do not appear in the session artifacts panel.",
            "Use `show_data_table` to preview a result, and call `publish_data_table` only when the user should keep the table as a deliverable artifact.",
            "Reuse an existing `data_table_id` when it fits.",
            reliability_line,
        ],
        hard_stops=[
            "Never invent rows, values, or aggregates; report only executed tool results.",
            "Never hand off raw SQL text as if it were executed data.",
            "Use catalog tools instead of `SHOW`, `DESCRIBE`, or `information_schema` when catalog discovery is available.",
            "Do not query the host filesystem or engine internals (`glob`, `read_parquet`, `read_csv`, `current_setting`); use the catalog tools and project tables/views.",
            data_source_hard_stop_line(),
            no_manual_workaround_line(
                task="run SQL, export CSV, or persist results",
                capability="`execute_sql` can produce the needed result in this session",
            ),
            "Use attached-data metadata only to choose tables or clarify ambiguity; describe file contents only from executed SQL results.",
        ],
        response_contract=[
            "State the answer using executed results only.",
            "Include the preview and `data_table_id` when downstream work needs them.",
            clarify_after_discovery_line(),
        ],
    )

    tools = (catalog_tools, sql_tools, knowledge_tools)
    session_state = (
        create_kontext_session_state(context.attached_data_sources)
        if context.attached_data_sources
        else None
    )

    logger.info(f"SQL agent spec built successfully for project {project_id}")
    return AgentSpec(
        descriptor=SQL_AGENT_DESCRIPTOR,
        instructions=instructions,
        role=(
            "Write and execute read-only SQL (SELECT) to retrieve data; return executed results "
            "and reusable `data_table_id` values when downstream work needs them."
        ),
        tools=tools,
        session_state=session_state,
        add_session_state_to_context=session_state is not None,
        config=config,
    )
