from __future__ import annotations

import json

import pytest

from kontext.agentic.blueprints.chart_agent import build_chart_spec
from kontext.agentic.blueprints.coordinator import build_coordinator_spec
from kontext.agentic.blueprints.notebook_agent import build_notebook_spec
from kontext.agentic.blueprints.python_agent import build_python_spec
from kontext.agentic.blueprints.sql_agent import build_sql_spec
from kontext.agentic.core import AgentCreationContext, AgentKind, Toolkit
from kontext.agentic.tools.notebook_tools import NotebookTools
from kontext.agentic.tools.python_tools import NotebookPythonTools
from kontext.agentic.utils import AgentConfigBuilder
from kontext.common.catalog.catalog_aliases import DataSourceScope
from kontext.common.contracts import AgentConfig, ModelRuntime, ResolvedModelConfig
from kontext.common.testing import InMemorySessionPersistence
from kontext.schema import (
    AttachedDataSource,
    AttachedDataTable,
    CatalogExecutionMode,
    CatalogSourceKind,
    FileFormatType,
    QueryEngineType,
)


def _native_scope(*, engine_type: QueryEngineType, alias: str = "warehouse") -> DataSourceScope:
    return DataSourceScope(
        connection_id="550e8400-e29b-41d4-a716-446655440099",
        alias=alias,
        display_name="Native Warehouse",
        provider_kind=CatalogSourceKind.ORACLEEXTERNAL,
        execution_mode=CatalogExecutionMode.NATIVEPUSHDOWN,
        engine_type=engine_type,
        is_federated=False,
        is_native_pushdown=True,
        is_ready=True,
    )


def _sample_config() -> AgentConfig:
    return AgentConfig(default_sample_limit=3, sql_dialect="DuckDB")


def _model_runtime() -> ModelRuntime:
    return ModelRuntime(
        binding=ResolvedModelConfig(
            canonical_model_id="openai/gpt-4.1-mini",
            source_type="user_managed",
            connection_kind="openai",
            display_name="Test",
        )
    )


def _context(sample_project, mock_service_provider, **overrides) -> AgentCreationContext:
    values = {
        "config": _sample_config(),
        "project": sample_project,
        "runtime_provider": mock_service_provider,
        "model": _model_runtime(),
        "session_persistence": InMemorySessionPersistence(),
        "session_id": "session-id",
        "user_id": "user-id",
        "query_session_id": "query-session-id",
    }
    values.update(overrides)
    return AgentCreationContext(**values)


def _tool_names(spec) -> list[str]:
    names: list[str] = []
    for tool in spec.tools:
        if isinstance(tool, Toolkit):
            names.append(type(tool).__name__)
        else:
            names.append(getattr(tool, "__name__", type(tool).__name__))
    return names


def _instructions(spec) -> str:
    return spec.instructions


@pytest.mark.asyncio
async def test_sql_spec_has_neutral_identity(sample_project, mock_service_provider) -> None:
    spec = await build_sql_spec(_context(sample_project, mock_service_provider))

    assert spec.descriptor.id is AgentKind.SQL
    assert not spec.members
    assert _tool_names(spec) == ["CatalogTools", "SqlTools", "KnowledgeTools"]


@pytest.mark.asyncio
async def test_coordinator_spec_composes_specialists_by_members(
    sample_project, mock_service_provider, monkeypatch
) -> None:
    monkeypatch.setattr(
        AgentConfigBuilder, "with_task_profile", staticmethod(lambda config, **_kwargs: config)
    )
    attached_data_sources = [
        AttachedDataSource(
            file_id="11111111-1111-4111-8111-111111111111",
            file_name="Financial Sample.xlsx",
            file_type=FileFormatType.EXCEL,
            tables=[
                AttachedDataTable(
                    entity_id="22222222-2222-4222-8222-222222222222",
                    namespace_name="bronze",
                    entity_name="Financial_Sample_Sheet1",
                    row_count=700,
                    column_names=["Segment", "Country", "Product"],
                )
            ],
        )
    ]

    spec = await build_coordinator_spec(
        _context(
            sample_project,
            mock_service_provider,
            attached_data_sources=attached_data_sources,
        )
    )

    assert spec.descriptor.id is AgentKind.COORDINATOR
    assert spec.members
    assert [member.descriptor.id for member in spec.members] == [
        AgentKind.SQL,
        AgentKind.CHART,
        AgentKind.NOTEBOOK,
        AgentKind.PYTHON,
    ]

    instructions = _instructions(spec)
    assert "notebooks and their Python blocks to Notebook Agent" in instructions
    assert "Delegate one step at a time" in instructions
    assert "Write each delegated task self-contained" in instructions
    assert "get an executed reusable `data_table_id` from SQL Agent first" in instructions
    assert "A data-and-chart notebook needs no Python blocks" in instructions
    assert "Report delivered artifacts, their IDs" in instructions
    assert "Pass reusable IDs and handles forward rather than pasting previews" in instructions
    assert "Do not ask the user to manually" in instructions
    assert "Ask the user only when discovery leaves genuine ambiguity" in instructions
    assert (
        "Do not claim platform limitations unless a tool in this run returned that error"
        in instructions
    )
    assert _tool_names(spec) == ["ProjectTools"]


@pytest.mark.asyncio
async def test_coordinator_routes_complex_analysis_to_notebooks(
    sample_project, mock_service_provider, monkeypatch
) -> None:
    monkeypatch.setattr(
        AgentConfigBuilder, "with_task_profile", staticmethod(lambda config, **_kwargs: config)
    )
    spec = await build_coordinator_spec(_context(sample_project, mock_service_provider))
    instructions = _instructions(spec)

    assert (
        "Route ML, statistical modeling, and multi-step dependent analysis to Notebook Agent; "
        "simple lookups stay with SQL Agent." in instructions
    )
    assert "Keep simple requests fast" in instructions
    assert "A data-and-chart notebook needs no Python blocks" in instructions
    assert "require their executed state before concluding" in instructions
    assert "include the `notebook_id` and executed block outputs" in instructions


@pytest.mark.asyncio
async def test_sql_spec_instructions_require_durable_reruns_for_downstream_handoffs(
    sample_project, mock_service_provider
) -> None:
    spec = await build_sql_spec(_context(sample_project, mock_service_provider))
    instructions = _instructions(spec)

    assert "Reuse an existing `data_table_id` when it fits" in instructions
    assert (
        "infer likely tables for business concepts through discovery before asking the user"
        in instructions
    )
    assert "Use `sample_records`" in instructions
    assert "SQL results are reusable working tables in the session workspace" in instructions
    assert (
        "call `publish_data_table` only when the user should keep the table as a deliverable artifact"
        in instructions
    )
    assert "Do not ask the user to manually run SQL, export CSV, or persist results" in instructions
    assert (
        "Ask a clarifying question only after discovery leaves genuine ambiguity." in instructions
    )
    assert (
        "Use catalog tools instead of `SHOW`, `DESCRIBE`, or `information_schema`" in instructions
    )
    assert (
        "Include the preview and `data_table_id` when downstream work needs them." in instructions
    )


@pytest.mark.asyncio
async def test_sql_spec_instructions_expose_available_data_sources(
    sample_project, mock_service_provider
) -> None:
    scope = DataSourceScope(
        connection_id="550e8400-e29b-41d4-a716-446655440000",
        alias="analytics",
        display_name="Prod Postgres",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        execution_mode=CatalogExecutionMode.DUCKDBFEDERATED,
        engine_type=QueryEngineType("DuckDB"),
        is_federated=True,
        is_native_pushdown=False,
        is_ready=True,
    )
    spec = await build_sql_spec(
        _context(
            sample_project,
            mock_service_provider,
            data_sources=[scope],
            working_tables_summary="- `workspace.main.dt_abc123` — Orders (data_table_id: abc)",
        )
    )
    instructions = _instructions(spec)

    assert "Available Data Sources" in instructions
    assert "`analytics` — Prod Postgres (federated DuckDB)" in instructions
    assert "Working Tables" in instructions
    assert "`workspace.main.dt_abc123`" in instructions
    assert "Do not ask the user for connection details" in instructions


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("engine_type", "expected_dialect"),
    [
        (QueryEngineType.SQLSERVER, "T-SQL"),
        (QueryEngineType.ORACLE, "Oracle SQL"),
    ],
)
async def test_sql_spec_uses_native_engine_dialect(
    sample_project,
    mock_service_provider,
    engine_type: QueryEngineType,
    expected_dialect: str,
) -> None:
    spec = await build_sql_spec(
        _context(
            sample_project,
            mock_service_provider,
            data_sources=[_native_scope(engine_type=engine_type)],
        )
    )
    instructions = _instructions(spec)

    assert f"`warehouse` ({expected_dialect})" in instructions


@pytest.mark.asyncio
async def test_chart_spec_instructions_keep_sql_persistence_internal(
    sample_project, mock_service_provider
) -> None:
    spec = await build_chart_spec(_context(sample_project, mock_service_provider))
    instructions = _instructions(spec)

    assert "session-resolvable handle" in instructions
    assert "ask the coordinator for an executed SQL result" in instructions
    assert "Charts render data as-is without aggregating." in instructions
    assert "Prefer tool defaults for optional presentation parameters" in instructions
    assert (
        "Ask a clarifying question only after discovery leaves genuine ambiguity." in instructions
    )
    assert (
        "Do not ask the user to manually run SQL, export CSV, or persist query results"
        in instructions
    )
    assert (
        "Do not claim platform limitations unless a tool in this run returned that error"
        in instructions
    )


@pytest.mark.asyncio
async def test_python_spec_can_disable_sql_tools(
    sample_project, mock_service_provider, monkeypatch
) -> None:
    monkeypatch.setattr(
        AgentConfigBuilder, "with_task_profile", staticmethod(lambda config, **_kwargs: config)
    )

    spec = await build_python_spec(
        _context(sample_project, mock_service_provider),
        include_sql_tools=False,
    )
    instructions = _instructions(spec)

    assert _tool_names(spec) == ["CatalogTools", "PythonTools"]
    assert "treat SQL Agent results as the source of truth" in instructions
    assert "never rebuild SQL results from preview literals" in instructions
    assert "For standalone analysis, run the final code" in instructions
    assert "Notebook Agent owns notebook blocks and their execution" in instructions
    assert "do not create, edit, delete, or run notebook blocks" in instructions
    assert "Do not use session-only helpers in notebook-bound code" in instructions
    assert "Use `search_catalog`, `discover`, and `inspect_entity_columns`" in instructions
    assert "Notebook-bound code must run from a fresh kernel" in instructions
    assert 'await execute_sql("SELECT ...", connection=None)' in instructions
    assert 'load inputs with `await kontext.load_data("<data_id_or_block_alias>")`' in instructions
    assert "Python execution is serialized per session" in instructions
    assert "run scripts in sequence or combine them, never in parallel" in instructions
    assert (
        "Use catalog tools instead of `SHOW`, `DESCRIBE`, or `information_schema`" in instructions
    )

    python_toolkit = next(tool for tool in spec.tools if tool.__class__.__name__ == "PythonTools")
    tool_names = [tool.__name__ for tool in python_toolkit.get_tool_callables()]
    assert "execute_python_code" not in tool_names
    assert "execute_python_script" in tool_names


@pytest.mark.asyncio
async def test_notebook_spec_python_instructions_require_handoff_and_persistence(
    sample_project, mock_service_provider, monkeypatch
) -> None:
    monkeypatch.setattr(
        AgentConfigBuilder, "with_task_profile", staticmethod(lambda config, **_kwargs: config)
    )

    spec = await build_notebook_spec(
        _context(sample_project, mock_service_provider),
        allow_python=True,
    )
    instructions = _instructions(spec)

    assert "Use Python blocks only when the task needs computation" in instructions
    assert "narrative, linked data tables, and charts are complete without them" in instructions
    assert (
        "Create or update a Python block, then run it with `execute_python_code` before finishing"
        in instructions
    )
    assert "blocks without execution state are incomplete" in instructions
    assert "Call it with only `notebook_id` and `block_id` on the saved block" in instructions
    assert "never batch `execute_python_code` calls" in instructions
    assert "omit `position`" in instructions
    assert "get_chart_config_schema` returns the exact required/optional fields" in instructions
    assert "add_chart` takes a flat camelCase config" in instructions
    assert "Verify execution state with `inspect_notebook_python_state`" in instructions
    assert "do not rewrite or re-execute a block just to silence a warning" in instructions
    assert "Plan the final cell list before creating any blocks" in instructions
    assert "Batch independent tool calls into the same assistant turn" in instructions
    assert "Python blocks must run from a fresh kernel" in instructions
    assert (
        "Notebook Agent owns the notebook end-to-end, including running its Python blocks"
        in instructions
    )
    assert (
        "Do not use session-scoped Python in place of notebook deliverable blocks" in instructions
    )
    assert "Do not treat notebook Python as final until it carries execution state." in instructions
    assert (
        "Confirm each Python block's execution state when Python blocks are present."
        in instructions
    )
    assert "link an aggregated SQL `data_table_id`" in instructions
    assert "prefer in-place edits because block IDs and Python execution state" in instructions

    callable_names = _spec_callable_names(spec)
    assert "execute_python_code" in callable_names
    assert "inspect_notebook_python_state" in callable_names
    assert "add_python" in callable_names
    assert "execute_python_script" not in callable_names


@pytest.mark.asyncio
async def test_notebook_spec_without_python_omits_python_capability(
    sample_project, mock_service_provider
) -> None:
    """allow_python=False must gate both the tools and their prompt guidance."""
    spec = await build_notebook_spec(_context(sample_project, mock_service_provider))
    instructions = _instructions(spec)

    assert "execute_python_code" not in instructions
    assert "add_python" not in _spec_callable_names(spec)
    assert "execute_python_code" not in _spec_callable_names(spec)


@pytest.mark.asyncio
async def test_notebook_spec_can_disable_charts(sample_project, mock_service_provider) -> None:
    """Chart tools are selectively composable; CRUD and data-table tools stay."""
    enabled = await build_notebook_spec(_context(sample_project, mock_service_provider))
    disabled = await build_notebook_spec(
        _context(sample_project, mock_service_provider),
        allow_charts=False,
    )

    enabled_names = _spec_callable_names(enabled)
    disabled_names = _spec_callable_names(disabled)

    assert "get_chart_config_schema" in enabled_names
    assert "add_chart" in enabled_names
    assert "import_chart" in enabled_names
    assert "edit_chart_block" in enabled_names
    for chart_tools in (
        "get_chart_config_schema",
        "add_chart",
        "import_chart",
        "edit_chart_block",
    ):
        assert chart_tools not in disabled_names
    # Only the chart tools are gated: block content and CRUD stay exposed.
    for block_tool in ("add_paragraph", "add_data_table", "delete_block", "get_notebook"):
        assert block_tool in disabled_names

    disabled_instructions = _instructions(disabled)
    assert "Use `import_chart` for standalone chart reuse" not in disabled_instructions


def _spec_callable_names(spec) -> list[str]:
    names: list[str] = []
    for tool in spec.tools:
        if isinstance(tool, Toolkit):
            names.extend(callable_.__name__ for callable_ in tool.get_tool_callables())
    return names


@pytest.mark.asyncio
async def test_notebook_spec_shares_editor_lock_between_mutation_and_execution(
    sample_project, mock_service_provider, monkeypatch
) -> None:
    """Block edits and execution must serialize on the same notebook document."""
    monkeypatch.setattr(
        AgentConfigBuilder, "with_task_profile", staticmethod(lambda config, **_kwargs: config)
    )
    spec = await build_notebook_spec(
        _context(sample_project, mock_service_provider),
        allow_python=True,
    )

    notebook_tools = next(tool for tool in spec.tools if isinstance(tool, NotebookTools))
    python_tools = next(tool for tool in spec.tools if isinstance(tool, NotebookPythonTools))
    assert notebook_tools._editor_lock is python_tools._editor_lock


@pytest.mark.asyncio
async def test_agent_tool_schemas_stay_within_budget(
    sample_project, mock_service_provider, monkeypatch
) -> None:
    """Guard the prompt surface against silent schema re-bloat.

    Tool schemas dominate each agent turn far more than instructions; the
    budgets below are the regression line after replacing the typed block-edit
    and chart-update unions with server-validated flat payloads.
    """
    from kontext.agentic.core import render_tool_schema

    monkeypatch.setattr(
        AgentConfigBuilder, "with_task_profile", staticmethod(lambda config, **_kwargs: config)
    )
    ctx = _context(sample_project, mock_service_provider)
    specs = {
        "coordinator": await build_coordinator_spec(ctx),
        "sql": await build_sql_spec(ctx),
        "chart": await build_chart_spec(ctx),
        "notebook": await build_notebook_spec(ctx, allow_python=True),
        "python": await build_python_spec(ctx, include_sql_tools=False),
    }
    budgets = {
        "coordinator": 2_000,
        "sql": 12_000,
        "chart": 15_000,
        "notebook": 21_000,
        "python": 5_000,
    }

    for name, spec in specs.items():
        total = 0
        for tool in spec.tools:
            if not isinstance(tool, Toolkit):
                continue
            for callable_ in tool.get_tool_callables():
                total += len(json.dumps(render_tool_schema(callable_, strict=False), default=str))
        assert total <= budgets[name], f"{name} tool schema grew to {total} chars"
