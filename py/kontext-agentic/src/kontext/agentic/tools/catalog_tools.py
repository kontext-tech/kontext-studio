"""Catalog discovery tools used by SQL and Python agents."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from kontext.agentic.core import RuntimeToolContextProtocol
from kontext.agentic.core.tools import tool_meta
from kontext.common.catalog.catalog_aliases import DataSourceScope, resolve_data_source_reference
from kontext.schema import (
    CatalogEntityStatsResult,
    CatalogListingResult,
    CatalogSearchResult,
    ColumnStatsModel,
    DiscoveryResult,
    DocumentSearchItem,
    ProjectModel,
    QueryEngineType,
)

from ..utils.guid_validation import validate_guid
from .kontext_toolkit import KontextToolkit, ToolkitScope

if TYPE_CHECKING:
    from kontext.catalog.indexing.document_index import DocumentSearchResult
    from kontext.common.protocols import (
        AIToolkitServiceProviderProtocol,
        CatalogManagementServiceProtocol,
    )
    from kontext.schema import (
        CatalogEntityDetail,
        CatalogEntitySummary,
        CatalogSearchItem,
        OkfConceptView,
    )

# Catalog metadata and document excerpts can be arbitrarily long. Tool results
# are replayed into every later turn of a run, so cap the free-text fields that
# the model rarely needs in full. Ids/names/types/counts stay untouched.
_MAX_COLUMN_DESCRIPTION_CHARS = 300
_MAX_DOCUMENT_EXCERPT_CHARS = 2000


def _truncate_text(value: str | None, limit: int) -> str | None:
    if isinstance(value, str) and len(value) > limit:
        return value[:limit].rstrip() + "..."
    return value


class CatalogTools(KontextToolkit):
    """Catalog-oriented discovery toolkit for namespace and entity exploration."""

    def __init__(
        self,
        project: ProjectModel | None = None,
        runtime_provider: AIToolkitServiceProviderProtocol | None = None,
        session_id: str | None = None,
        chat_session_id: str | None = None,
        include_catalog_search: bool | None = None,
        include_catalog_listing_tools: bool | None = None,
        scope: ToolkitScope | None = None,
    ) -> None:
        can_list_catalog = (
            include_catalog_listing_tools
            if include_catalog_listing_tools is not None
            else (runtime_provider is None or runtime_provider.get_catalog_service() is not None)
        )
        can_search_catalog = (
            include_catalog_search
            if include_catalog_search is not None
            else (
                runtime_provider is None or runtime_provider.get_catalog_index_service() is not None
            )
        )

        tools: list[Callable[..., Any]] = [self.search_catalog] if can_search_catalog else []

        if can_list_catalog:
            tools.extend([self.list_namespaces, self.list_entities])
        tools.append(self.inspect_entity_columns)
        tools.append(self.discover)

        super().__init__(
            name="CatalogTools",
            project=project,
            runtime_provider=runtime_provider,
            session_id=session_id,
            chat_session_id=chat_session_id,
            scope=scope,
            tools=tools,
        )
        validate_guid(self.project_id, "project_id")

        # Entity summaries are stable within a run; cache them per
        # (connection, namespace) pair so repeated lookups do not re-list.
        self._entities_cache: dict[tuple[str, str | None], list[CatalogEntitySummary]] = {}

    def _catalog_service(self) -> CatalogManagementServiceProtocol:
        if self.runtime_provider is None:
            raise RuntimeError(
                "Catalog metadata is unavailable in this runtime: "
                "runtime provider is not configured."
            )
        service = self.runtime_provider.get_catalog_service()
        if service is None:
            raise RuntimeError("Catalog metadata is unavailable in this runtime.")
        return service

    async def _ready_scopes(self) -> list[DataSourceScope]:
        scopes = await self.ensure_data_sources()
        return [scope for scope in scopes if scope.is_ready]

    async def _scope_by_connection_id(self, connection_id: str | None) -> DataSourceScope | None:
        if not connection_id:
            return None
        scopes = await self.ensure_data_sources()
        return next(
            (scope for scope in scopes if scope.connection_id == str(connection_id)),
            None,
        )

    async def _list_entities_cached(
        self, connection_id: str, namespace_name: str | None
    ) -> list[CatalogEntitySummary]:
        """List entities for a connection/namespace once per run, then serve from cache."""
        cache_key = (connection_id, namespace_name)
        if cache_key not in self._entities_cache:
            self._entities_cache[cache_key] = await self._catalog_service().list_entities(
                connection_id=connection_id,
                namespace_name=namespace_name,
            )
        return self._entities_cache[cache_key]

    @staticmethod
    def _build_column_stats(detail: CatalogEntityDetail) -> list[ColumnStatsModel]:
        return [
            ColumnStatsModel(
                column_name=column.name,
                stats_source=column.data_type,
                samples=[
                    {
                        "nullable": column.nullable,
                        "ordinal_position": column.ordinal_position,
                        "description": _truncate_text(
                            column.description, _MAX_COLUMN_DESCRIPTION_CHARS
                        ),
                    }
                ],
            )
            for column in detail.columns
        ]

    @tool_meta(CatalogListingResult, display_name="List Namespaces", emit_tool_call=True)
    async def list_namespaces(self) -> str:
        """List namespaces across all available data sources."""
        try:
            catalog = self._catalog_service()
            scopes = await self._ready_scopes()
            rows: list[dict[str, Any]] = []
            for scope in scopes:
                namespaces = await catalog.list_namespaces(connection_id=scope.connection_id)
                for namespace in namespaces:
                    rows.append(
                        {
                            "catalog": scope.alias,
                            "schema": namespace.name,
                            "qualified_schema": f"{scope.alias}.{namespace.name}",
                            "connection": scope.display_name,
                            "entity_count": namespace.entity_count,
                        }
                    )
            return self._wrap_result(
                CatalogListingResult(
                    success=True,
                    objects_count=len(rows),
                    objects=self.format_as_table(rows, format="csv", max_items=None),
                    message=(
                        f"Found {len(rows)} namespaces across {len(scopes)} data source(s). "
                        "Reference tables as `catalog.schema.table`."
                    ),
                )
            )
        except Exception as exc:
            return self._wrap_result(
                CatalogListingResult(
                    success=False,
                    objects_count=0,
                    objects="",
                    message=f"Failed to list namespaces: {exc}",
                )
            )

    @tool_meta(CatalogListingResult, display_name="List Catalog Entities", emit_tool_call=True)
    async def list_entities(
        self,
        namespace_name: str | None = None,
        catalog: str | None = None,
    ) -> str:
        """List entities across available data sources, optionally filtered by catalog or namespace.

        :param namespace_name: Optional namespace/schema to filter by across data sources.
        :param catalog: Optional catalog alias to filter to one data source.
        """
        try:
            self._catalog_service()
            scopes = await self._ready_scopes()
            if catalog:
                selected = resolve_data_source_reference(await self.ensure_data_sources(), catalog)
                scopes = [selected]

            rows: list[dict[str, Any]] = []
            for scope in scopes:
                entities = await self._list_entities_cached(scope.connection_id, namespace_name)
                for entity in entities:
                    rows.append(
                        {
                            "catalog": scope.alias,
                            "qualified_name": scope.qualified_name(
                                entity.namespace_name, entity.entity_name
                            ),
                            "namespace": entity.namespace_name,
                            "entity_name": entity.entity_name,
                            "entity_type": entity.entity_type.value
                            if hasattr(entity.entity_type, "value")
                            else str(entity.entity_type),
                            "column_count": entity.column_count,
                            "row_count": entity.row_count,
                            "connection": scope.display_name,
                        }
                    )
            scope_label = namespace_name or "all namespaces"
            return self._wrap_result(
                CatalogListingResult(
                    success=True,
                    objects_count=len(rows),
                    objects=self.format_as_table(rows, format="csv", max_items=None),
                    message=(
                        f"Found {len(rows)} catalog entities in {scope_label} "
                        f"across {len(scopes)} data source(s)."
                    ),
                )
            )
        except Exception as exc:
            return self._wrap_result(
                CatalogListingResult(
                    success=False,
                    objects_count=0,
                    objects="",
                    message=f"Failed to list catalog entities: {exc}",
                )
            )

    @tool_meta(
        CatalogEntityStatsResult,
        display_name="Inspect Entity Columns",
        emit_tool_call=False,
    )
    async def inspect_entity_columns(
        self,
        namespace_name: str,
        object_name: str,
        catalog: str | None = None,
    ) -> str:
        """Inspect normalized catalog columns for a namespace/entity pair.

        :param namespace_name: Namespace/schema of the entity.
        :param object_name: Entity/table name.
        :param catalog: Optional catalog alias to disambiguate when several data sources share a name.
        """
        try:
            scopes = await self._ready_scopes()
            if catalog:
                scopes = [resolve_data_source_reference(await self.ensure_data_sources(), catalog)]

            matches: list[tuple[DataSourceScope, Any]] = []
            for scope in scopes:
                entities = await self._list_entities_cached(scope.connection_id, namespace_name)
                entity = next(
                    (item for item in entities if item.entity_name == object_name),
                    None,
                )
                if entity is not None:
                    matches.append((scope, entity))

            if not matches:
                raise ValueError(
                    f"Catalog entity '{namespace_name}.{object_name}' not found in any "
                    "available data source."
                )
            if len(matches) > 1:
                aliases = ", ".join(scope.alias for scope, _ in matches)
                raise ValueError(
                    f"Catalog entity '{namespace_name}.{object_name}' exists in multiple "
                    f"data sources ({aliases}); pass `catalog` to choose one."
                )

            scope, entity = matches[0]
            detail = await self._catalog_service().get_entity_detail(entity.id)
            if detail is None:
                raise ValueError(f"Catalog detail for '{namespace_name}.{object_name}' not found")

            qualified_name = scope.qualified_name(namespace_name, object_name)
            column_stats = self._build_column_stats(detail)
            return self._wrap_result(
                CatalogEntityStatsResult(
                    success=True,
                    message=(
                        f"Found {len(column_stats)} columns for {qualified_name} "
                        f"(catalog `{scope.alias}`)."
                    ),
                    catalog_connection_id=scope.connection_id,
                    namespace_name=namespace_name,
                    object_id=entity.id,
                    object_name=object_name,
                    column_stats=column_stats,
                    stats_count=len(column_stats),
                )
            )
        except Exception as exc:
            return self._wrap_result(
                CatalogEntityStatsResult(
                    success=False,
                    namespace_name=namespace_name,
                    object_name=object_name,
                    message=f"Failed to inspect entity columns: {exc}",
                )
            )

    async def _search_catalog_items(self, query: str, limit: int) -> list[CatalogSearchItem]:
        if not self.runtime_provider:
            raise ValueError("Runtime provider is required for catalog search")
        service = self.runtime_provider.get_catalog_index_service(catalog_connection_id=None)
        if service is None:
            raise RuntimeError(
                "Catalog search is unavailable in this runtime. "
                "Use in-process/server runtime with vector dependencies enabled."
            )
        items = await service.search(
            query=query,
            engine_type=QueryEngineType("DuckDB"),
            limit=limit,
            catalog_connection_id=None,
        )
        decorated: list[CatalogSearchItem] = []
        for item in items:
            scope = await self._scope_by_connection_id(item.connection_id)
            if scope is not None:
                item = item.model_copy(
                    update={
                        "catalog": scope.alias,
                        "qualified_name": scope.qualified_name(item.schema_name, item.table_name),
                        "connection_name": scope.display_name,
                    }
                )
            else:
                item = item.model_copy(
                    update={"qualified_name": f"{item.schema_name}.{item.table_name}"}
                )
            decorated.append(item)
        return decorated

    @tool_meta(
        CatalogSearchResult,
        display_name="Search Catalog Tables And Columns",
        strict=True,
        description=(
            "Search catalog tables and columns relevant to the request. "
            "Use this before SQL metadata statements such as SHOW TABLES or DESCRIBE. "
            "The `query` argument is required. "
            "Example: search_catalog(query='customer orders tables', limit=5)."
        ),
    )
    async def search_catalog(
        self, query: str, limit: int = 5, run_context: RuntimeToolContextProtocol | None = None
    ) -> str:
        """Search the semantic catalog index for relevant entities across all data sources."""
        try:
            found_tables = await self._search_catalog_items(query, limit)
            message = (
                f"Found {len(found_tables)} entities."
                if found_tables
                else "No relevant entities found."
            )
            return self._create_result(
                success=True,
                result_class=CatalogSearchResult,
                message=message,
                tables=found_tables,
            )
        except Exception as exc:
            return self._create_result(
                success=False,
                result_class=CatalogSearchResult,
                message="Search failed",
                error=str(exc),
            )

    @tool_meta(DiscoveryResult, display_name="Discover Data Context", emit_tool_call=True)
    async def discover(self, query: str, limit: int = 5) -> str:
        """Search tables, curated knowledge, and project documents in a single call.

        Prefer this to answer a discovery step that would otherwise require
        separate catalog, knowledge, and document search calls. Any source that
        is unavailable in the current runtime is skipped rather than failing the
        whole call.

        :param query: Natural language description of what you need.
        :param limit: Maximum results per source (default 5).
        """
        errors: dict[str, str] = {}

        async def search_tables() -> list[CatalogSearchItem]:
            try:
                return await self._search_catalog_items(query, limit)
            except Exception as exc:
                errors["tables"] = str(exc)
                return []

        async def search_concepts() -> list[OkfConceptView]:
            try:
                service = (
                    self.runtime_provider.get_knowledge_service() if self.runtime_provider else None
                )
                if service is None:
                    raise RuntimeError("Curated knowledge is unavailable in this runtime.")
                report = await service.search_concepts_with_report(query, limit=limit)
                return report.concepts
            except Exception as exc:
                errors["knowledge"] = str(exc)
                return []

        async def search_documents() -> list[DocumentSearchResult]:
            try:
                from kontext.catalog import DocumentIndexService
                from kontext.common.protocols import resolve_agent_runtime_storage_provider

                runtime_storage_provider = resolve_agent_runtime_storage_provider(
                    self.runtime_provider
                )
                service = DocumentIndexService(
                    project_id=self.project_id,
                    runtime_provider=runtime_storage_provider,
                )
                return await service.search(query, limit=limit)
            except Exception as exc:
                errors["documents"] = str(exc)
                return []

        tables, concepts, documents = await asyncio.gather(
            search_tables(), search_concepts(), search_documents()
        )

        return self._wrap_result(
            DiscoveryResult(
                success=bool(tables or concepts or documents) or not errors,
                message=(
                    f"Found {len(tables)} tables, {len(concepts)} curated concepts, "
                    f"and {len(documents)} document excerpts."
                ),
                query=query,
                tables=tables,
                concepts=concepts,
                documents=[
                    DocumentSearchItem(
                        source=item.source,
                        content=_truncate_text(item.content, _MAX_DOCUMENT_EXCERPT_CHARS) or "",
                        score=item.score,
                    )
                    for item in documents
                ],
                errors=errors or None,
            )
        )
