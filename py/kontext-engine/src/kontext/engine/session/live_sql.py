"""Native live SQL execution engines for direct database pushdown."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, RowMapping

from kontext.common.catalog.connector_specs import (
    CatalogConnectorSpec,
    build_sqlalchemy_connection_url,
    get_catalog_connector_spec,
)
from kontext.common.protocols import IQuerySessionServiceProtocol
from kontext.common.pydantic import KontextBaseModel
from kontext.common.query.sql_safety import normalize_read_only_sql
from kontext.data import CatalogDataService
from kontext.schema import (
    CatalogConnection,
    DataColumn,
    DataTable,
)


class LiveSqlSessionConfig(KontextBaseModel):
    """Configuration for direct live SQL engines."""

    project_id: str
    catalog_connection_id: str
    session_id: str | None = None
    shadow: bool = False


class LiveSqlQueryEngine:
    """SQLAlchemy-backed query engine for native pushdown providers."""

    def __init__(
        self,
        config: LiveSqlSessionConfig,
        *,
        query_session_service: IQuerySessionServiceProtocol | None = None,
    ) -> None:
        self.config = config
        self._query_session_service = query_session_service
        self._catalog_data_service = CatalogDataService(config.project_id)
        self._engine: Engine | None = None
        self._connection: CatalogConnection | None = None
        self._secret_value: str | None = None
        self._spec: CatalogConnectorSpec | None = None
        self.logger = logging.getLogger(f"engine.live_sql.{config.catalog_connection_id}")

    async def connect(self) -> None:
        if self._engine is not None:
            return

        connection = await self._catalog_data_service.get_connection_async(
            self.config.catalog_connection_id
        )
        if connection is None:
            raise ValueError(f"Catalog connection {self.config.catalog_connection_id} not found")

        self._connection = connection
        self._spec = get_catalog_connector_spec(connection.provider_kind)
        self._secret_value = await self._catalog_data_service.get_connection_secret_async(
            connection.id or ""
        )
        self._engine = create_engine(
            build_sqlalchemy_connection_url(connection, self._secret_value),
            pool_pre_ping=True,
        )

    def _fetch_rows(
        self, sql: str, params: dict[str, Any], max_rows: int
    ) -> tuple[list[str], list[Any]]:
        """Execute *sql* and fetch at most ``max_rows + 1`` rows (blocking).

        Fetching one extra row lets the caller detect truncation without
        materializing the entire result set.
        """
        engine = self._require_engine()
        with engine.connect() as connection:
            result = connection.execute(text(sql), params)
            columns = [
                # `result` is a SQLAlchemy `Result`, not a mapping: iterating it
                # yields rows, so `result.keys()` (SIM118's "no-op" suggestion)
                # is required here to get column names.
                str(name)
                for name in result.keys()  # noqa: SIM118
            ]
            rows = result.fetchmany(max_rows + 1)
        return columns, list(rows)

    async def execute_query(
        self, sql: str, params: dict[str, Any] | None = None
    ) -> list[RowMapping]:
        sql = normalize_read_only_sql(sql)
        engine = self._require_engine()

        def _run() -> list[RowMapping]:
            with engine.connect() as connection:
                result = connection.execute(text(sql), params or {})
                return list(result.mappings().all())

        return await asyncio.to_thread(_run)

    async def fetch_data_table(
        self, sql: str, params: dict[str, Any] | None = None, max_rows: int = 1000
    ) -> DataTable:
        sql = normalize_read_only_sql(sql)
        column_names, rows = await asyncio.to_thread(self._fetch_rows, sql, params or {}, max_rows)
        columns = [DataColumn(name=name, type="unknown", is_nullable=True) for name in column_names]
        has_more = len(rows) > max_rows
        if has_more:
            rows = rows[:max_rows]
            self.logger.info("Result truncated to %d of more rows for data table", max_rows)
        return DataTable(
            columns=columns,
            rows=[[self._to_json_value(value) for value in row] for row in rows],
            row_count=len(rows),
        )

    async def validate_sql(self, sql: str) -> tuple[bool, str | None]:
        engine = self._require_engine()

        def _run() -> tuple[bool, str | None]:
            connection = engine.connect()
            transaction = connection.begin()
            try:
                result = connection.execute(text(sql))
                if result.returns_rows:
                    result.fetchmany(1)
                transaction.rollback()
                return True, None
            except Exception as exc:
                if transaction.is_active:
                    transaction.rollback()
                return False, str(exc)
            finally:
                connection.close()

        return await asyncio.to_thread(_run)

    async def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None

    def _require_engine(self) -> Engine:
        if self._engine is None:
            raise ValueError("Live SQL engine is not connected")
        self._require_connection()
        self._require_spec()
        return self._engine

    def _require_connection(self) -> CatalogConnection:
        if self._connection is None:
            raise ValueError("Live SQL engine is not connected")
        return self._connection

    def _require_spec(self) -> CatalogConnectorSpec:
        if self._spec is None:
            raise ValueError("Live SQL engine is not connected")
        return self._spec

    @staticmethod
    def _to_json_value(value: Any) -> Any:
        if value is None or isinstance(value, str | int | float | bool):
            return value
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, datetime):
            return value.isoformat()
        return str(value)
