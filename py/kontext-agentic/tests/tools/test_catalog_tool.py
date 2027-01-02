"""Tests for catalog discovery tooling."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, MagicMock

import pytest

from kontext.agentic.core.tools import get_declared_tool_meta
from kontext.agentic.tools.catalog_tool import CatalogTools
from kontext.schema import (
    CatalogEntityStatsResult,
    ChatSessionModel,
    DiscoveryResult,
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
async def test_catalog_tools_prefer_chat_default_connection(
    mock_service_provider,
    sample_project,
):
    chat_session_service = MagicMock()
    chat_session_service.get_session = AsyncMock(
        return_value=ChatSessionModel.model_construct(
            id="550e8400-e29b-41d4-a716-446655440020",
            project_id=sample_project.id,
            session_name="Chat Session",
            date_created=datetime.now(UTC),
            python_execution_approval_mode="auto",
            is_deleted=False,
            default_catalog_connection_id="550e8400-e29b-41d4-a716-446655440021",
            default_namespace="crm",
            engine_type="duckdb",
        )
    )
    mock_service_provider.get_chat_session_service.return_value = chat_session_service

    catalog_service = MagicMock()
    catalog_service.list_connections = AsyncMock()
    catalog_service.list_namespaces = AsyncMock(return_value=[])
    mock_service_provider.get_catalog_service.return_value = catalog_service
    toolkit = CatalogTools(
        project=sample_project,
        runtime_provider=mock_service_provider,
        chat_session_id="550e8400-e29b-41d4-a716-446655440020",
    )

    await toolkit.list_namespaces()

    catalog_service.list_connections.assert_not_awaited()
    catalog_service.list_namespaces.assert_awaited_once_with(
        connection_id="550e8400-e29b-41d4-a716-446655440021"
    )


def _catalog_toolkit_with_entities(mock_service_provider, sample_project):
    catalog_service = MagicMock()
    catalog_service.list_entities = AsyncMock(
        return_value=[
            SimpleNamespace(id="entity-orders", entity_name="orders"),
            SimpleNamespace(id="entity-customers", entity_name="customers"),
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
    toolkit = CatalogTools(project=sample_project, runtime_provider=mock_service_provider)
    toolkit.catalog_connection_id = "550e8400-e29b-41d4-a716-446655440021"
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
    toolkit.catalog_connection_id = "550e8400-e29b-41d4-a716-446655440021"

    payload = json.loads(await toolkit.discover(query="orders"))

    assert payload["type"] == "discovery"
    assert payload["success"] is False
    assert payload["tables"] == []
    assert payload["concepts"] == []
    assert "tables" in payload["errors"]
    assert "knowledge" in payload["errors"]
