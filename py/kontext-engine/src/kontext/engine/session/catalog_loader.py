"""Catalog loading utilities for DuckDB session bootstrap."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from kontext.common.catalog.catalog_aliases import (
    DataSourceScope,
    composite_catalog_revision,
    resolve_data_source_scopes,
)
from kontext.data import CatalogDataService
from kontext.schema import (
    CatalogConnection,
    CatalogEntityDetail,
    CatalogSourceKind,
)


@dataclass
class LoadedCatalog:
    """One attached catalog loaded for a query session."""

    connection: CatalogConnection
    alias: str
    entities_by_namespace: dict[str, list[CatalogEntityDetail]]
    is_lakehouse: bool
    total_entities: int


@dataclass
class ProjectCatalogLoadResult:
    """Loaded catalog metadata scoped for a query session."""

    catalogs: list[LoadedCatalog]
    total_entities: int
    revision: str | None
    data_sources: list[DataSourceScope]


class CatalogLoader:
    """Loads normalized catalog entities for DuckDB session bootstrap."""

    def __init__(self, project_id: str, logger: logging.Logger | None = None) -> None:
        self.project_id = str(project_id)
        self.logger = logger or logging.getLogger(__name__)
        self._catalog_data_service = CatalogDataService(self.project_id)

    async def load_project_catalog(self) -> ProjectCatalogLoadResult:
        connections = await self._catalog_data_service.list_connections_async()
        data_sources = resolve_data_source_scopes(connections)
        connections_by_id = {str(connection.id): connection for connection in connections}

        catalogs: list[LoadedCatalog] = []
        for source in data_sources:
            if not source.is_federated or not source.is_ready:
                continue
            connection = connections_by_id[source.connection_id]
            entities = await self._catalog_data_service.list_entity_details_for_connection_async(
                source.connection_id
            )
            entities_by_namespace: dict[str, list[CatalogEntityDetail]] = {}
            for entity in entities:
                namespace_name = entity.entity.namespace_name or "default"
                entities_by_namespace.setdefault(namespace_name, []).append(entity)
            catalogs.append(
                LoadedCatalog(
                    connection=connection,
                    alias=source.alias,
                    entities_by_namespace=entities_by_namespace,
                    is_lakehouse=connection.provider_kind == CatalogSourceKind.ICEBERGINTERNAL,
                    total_entities=sum(len(items) for items in entities_by_namespace.values()),
                )
            )

        if not catalogs:
            raise RuntimeError("No ready data sources found for project")

        revision = composite_catalog_revision(connections)
        total_entities = sum(catalog.total_entities for catalog in catalogs)
        self.logger.info(
            "Loaded %d catalog entities across %d data source(s): %s",
            total_entities,
            len(catalogs),
            ", ".join(catalog.alias for catalog in catalogs),
        )
        return ProjectCatalogLoadResult(
            catalogs=catalogs,
            total_entities=total_entities,
            revision=revision,
            data_sources=data_sources,
        )
