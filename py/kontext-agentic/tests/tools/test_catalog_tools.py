"""Tests for catalog discovery tooling."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, MagicMock

import pytest

from kontext.agentic.core.tools import get_declared_tool_meta
from kontext.agentic.tools.catalog_tools import CatalogTools
from kontext.agentic.tools.kontext_toolkit import ToolkitScope
from kontext.common.catalog.catalog_aliases import DataSourceScope
from kontext.schema import (
    CatalogEntityStatsResult,
    CatalogExecutionMode,
    CatalogSourceKind,
    DiscoveryResult,
    QueryEngineType,
)


def _scope(
    *,
    connection_id: str = "550e8400-e29b-41d4-a716-446655440021",
    alias: str = "analytics",
    display_name: str = "Prod Postgres",
    provider_kind: CatalogSourceKind = CatalogSourceKind.POSTGRESQLEXTERNAL,
    is_federated: bool = True,
) -> DataSourceScope:
    return DataSourceScope(
        connection_id=connection_id,
        alias=alias,
        display_name=display_name,
        provider_kind=provider_kind,
        execution_mode=(
            CatalogExecutionMode.DUCKDBFEDERATED
            if is_federated
            else CatalogExecutionMode.NATIVEPUSHDOWN
        ),
        engine_type=QueryEngineType("DuckDB"),
        is_federated=is_federated,
        is_native_pushdown=not is_federated,
        is_ready=True,
    )


def _toolkit(mock_service_provider, sample_project, *scopes: DataSourceScope) -> CatalogTools:
    return CatalogTools(
        project=sample_project,
        runtime_provider=mock_service_provider,
        scope=ToolkitScope(
            project=sample_project,
            runtime_provider=mock_service_provider,
            data_sources=tuple(scopes),
        ),
    )


def test_search_catalog_has_strict_runtime_metadata(
    mock_service_provider,
    sample_project,
):
    toolkit = CatalogTools(
        project=sample_project,
        runtime_provider=mock_service_provider,
    )

    meta = get_declared_tool_meta(toolkit.search_catalog)

    assert meta is not None
    assert meta.strict is True
    assert meta.description is not None
    assert "query" in meta.description
    assert "SHOW TABLES" in meta.description


def test_catalog_tools_prioritize_search_when_available(
    mock_service_provider,
    sample_project,
):
    toolkit = CatalogTools(
        project=sample_project,
        runtime_provider=mock_service_provider,
    )

    tool_names = [tool.__name__ for tool in toolkit._tools]

    assert tool_names[0] == "search_catalog"


def test_catalog_tools_declare_typed_result_classes():
    """Inspection and discovery tools must declare their generated result models."""

    inspect_meta = get_declared_tool_meta(CatalogTools.inspect_entity_columns)
    discovery_meta = get_declared_tool_meta(CatalogTools.discover)
    assert inspect_meta is not None
    assert discovery_meta is not None
    assert inspect_meta.result_class is CatalogEntityStatsResult
    assert discovery_meta.result_class is DiscoveryResult


@pytest.mark.asyncio
async def test_list_namespaces_covers_all_ready_data_sources(
    mock_service_provider,
    sample_project,
):
    lakehouse_scope = _scope(
        connection_id="550e8400-e29b-41d4-a716-446655440020",
        alias="lakehouse",
        display_name="Default Lakehouse",
        provider_kind=CatalogSourceKind.ICEBERGINTERNAL,
    )
    analytics_scope = _scope()
    catalog_service = MagicMock()

    async def _list_namespaces(*, connection_id: str | None = None):
        if connection_id == lakehouse_scope.connection_id:
            return [SimpleNamespace(name="bronze", display_name="Bronze", entity_count=2)]
        return [SimpleNamespace(name="public", display_name="Public", entity_count=5)]

    catalog_service.list_namespaces = AsyncMock(side_effect=_list_namespaces)
    mock_service_provider.get_catalog_service.return_value = catalog_service
    toolkit = _toolkit(mock_service_provider, sample_project, lakehouse_scope, analytics_scope)

    payload = json.loads(await toolkit.list_namespaces())

    assert payload["success"] is True
    assert payload["objectsCount"] == 2
    assert "lakehouse" in payload["objects"]
    assert "analytics" in payload["objects"]
    assert "lakehouse.bronze" in payload["objects"]
    assert "analytics.public" in payload["objects"]
    assert catalog_service.list_namespaces.await_count == 2


def _catalog_toolkit_with_entities(mock_service_provider, sample_project):
    catalog_service = MagicMock()
    catalog_service.list_entities = AsyncMock(
        return_value=[
            SimpleNamespace(
                id="entity-orders",
                entity_name="orders",
                namespace_name="crm",
                entity_type=SimpleNamespace(value="table"),
                column_count=3,
                row_count=10,
            ),
            SimpleNamespace(
                id="entity-customers",
                entity_name="customers",
                namespace_name="crm",
                entity_type=SimpleNamespace(value="table"),
                column_count=3,
                row_count=20,
            ),
        ]
    )
    catalog_service.get_entity_detail = AsyncMock(
        return_value=SimpleNamespace(
            columns=[
                SimpleNamespace(
                    name="id",
                    data_type="INTEGER",
                    nullable=False,
                    ordinal_position=1,
                    description=None,
                )
            ]
        )
    )
    mock_service_provider.get_catalog_service.return_value = catalog_service
    toolkit = _toolkit(mock_service_provider, sample_project, _scope())
    return toolkit


@pytest.mark.asyncio
async def test_inspect_entity_columns_reports_columns_and_missing(
    mock_service_provider, sample_project
):
    toolkit = _catalog_toolkit_with_entities(mock_service_provider, sample_project)

    payload = json.loads(
        await toolkit.inspect_entity_columns(namespace_name="crm", object_name="orders")
    )
    assert payload["success"] is True
    assert payload["type"] == "catalog_entity_stats"
    assert payload["statsCount"] == 1
    assert payload["columnStats"][0]["columnName"] == "id"
    assert payload["catalogConnectionId"] == "550e8400-e29b-41d4-a716-446655440021"

    missing = json.loads(
        await toolkit.inspect_entity_columns(namespace_name="crm", object_name="missing")
    )
    assert missing["success"] is False

    # One listing per namespace, cached across lookups.
    data_service = cast(
        MagicMock,
        mock_service_provider.get_catalog_service.return_value,
    )
    data_service.list_entities.assert_awaited_once()
    assert data_service.get_entity_detail.await_count == 1


@pytest.mark.asyncio
async def test_inspect_entity_columns_truncates_long_descriptions(
    mock_service_provider, sample_project
):
    toolkit = _catalog_toolkit_with_entities(mock_service_provider, sample_project)
    long_description = "x" * 1000
    catalog_service = mock_service_provider.get_catalog_service.return_value
    catalog_service.get_entity_detail = AsyncMock(
        return_value=SimpleNamespace(
            columns=[
                SimpleNamespace(
                    name="id",
                    data_type="INTEGER",
                    nullable=False,
                    ordinal_position=1,
                    description=long_description,
                )
            ]
        )
    )

    payload = json.loads(
        await toolkit.inspect_entity_columns(namespace_name="crm", object_name="orders")
    )

    description = payload["columnStats"][0]["samples"][0]["description"]
    assert description.endswith("...")
    assert len(description) < len(long_description)


@pytest.mark.asyncio
async def test_inspect_entity_columns_requires_catalog_when_ambiguous(
    mock_service_provider, sample_project
):
    catalog_service = MagicMock()
    catalog_service.list_entities = AsyncMock(
        return_value=[
            SimpleNamespace(
                id="entity-orders",
                entity_name="orders",
                namespace_name="public",
                entity_type=SimpleNamespace(value="table"),
                column_count=1,
                row_count=1,
            )
        ]
    )
    catalog_service.get_entity_detail = AsyncMock(
        return_value=SimpleNamespace(
            columns=[
                SimpleNamespace(
                    name="id",
                    data_type="INTEGER",
                    nullable=False,
                    ordinal_position=1,
                    description=None,
                )
            ]
        )
    )
    mock_service_provider.get_catalog_service.return_value = catalog_service
    first = _scope(connection_id="550e8400-e29b-41d4-a716-446655440031", alias="first")
    second = _scope(connection_id="550e8400-e29b-41d4-a716-446655440032", alias="second")
    toolkit = _toolkit(mock_service_provider, sample_project, first, second)

    ambiguous = json.loads(
        await toolkit.inspect_entity_columns(namespace_name="public", object_name="orders")
    )
    assert ambiguous["success"] is False
    assert "first" in ambiguous["message"]
    assert "second" in ambiguous["message"]

    resolved = json.loads(
        await toolkit.inspect_entity_columns(
            namespace_name="public", object_name="orders", catalog="second"
        )
    )
    assert resolved["success"] is True
    assert resolved["catalogConnectionId"] == second.connection_id


@pytest.mark.asyncio
async def test_list_namespaces_reports_missing_provider_catalog_service(
    mock_service_provider, sample_project
):
    mock_service_provider.get_catalog_service.return_value = None
    toolkit = CatalogTools(project=sample_project, runtime_provider=mock_service_provider)

    payload = json.loads(await toolkit.list_namespaces())

    assert payload["success"] is False
    assert "Catalog metadata is unavailable in this runtime" in payload["message"]


@pytest.mark.asyncio
async def test_discover_degrades_gracefully_when_sources_unavailable(
    mock_service_provider, sample_project
):
    mock_service_provider.get_catalog_index_service.return_value = None
    mock_service_provider.get_knowledge_service.return_value = None

    toolkit = CatalogTools(project=sample_project, runtime_provider=mock_service_provider)

    payload = json.loads(await toolkit.discover(query="orders"))

    assert payload["type"] == "discovery"
    assert payload["success"] is False
    assert payload["tables"] == []
    assert payload["concepts"] == []
    assert "tables" in payload["errors"]
    assert "knowledge" in payload["errors"]
