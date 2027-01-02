"""
DuckDB Query Session Module for Kontext Data Lake

This module creates and manages in-memory DuckDB query sessions initialized
with the project's data sources. Every session exposes a uniform three-part
naming layout:

- ``lakehouse.<namespace>.<table>`` — internal Iceberg lakehouse views
- ``<alias>.<schema>.<table>`` — DuckDB-federated external connections
  (DuckDB, SQLite, PostgreSQL, MySQL)
- ``workspace.main.<name>`` — current chat working tables for this execution

Sessions are always in-memory: catalogs, attachments, and views are rebuilt
from the project catalog on every connect and nothing is persisted between
executions.
"""

import asyncio
import functools
import logging
import os
import re
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import duckdb
import pyarrow as pa

from kontext.common.catalog.catalog_aliases import (
    LAKEHOUSE_CATALOG,
    WORKSPACE_CATALOG,
)
from kontext.common.constants import DatabaseEnvVars, QueryConstants
from kontext.common.protocols import (
    QueryRuntimeProviderProtocol,
    QuerySessionServiceProtocol,
)
from kontext.common.pydantic import KontextBaseModel
from kontext.common.query.duckdb_config import (
    configure_duckdb_engine,
    get_duckdb_config,
)
from kontext.common.query.engine import WorkingTable
from kontext.common.query.sql_safety import normalize_read_only_sql, reject_filesystem_sql
from kontext.common.utils.path_policy import ensure_within_allowed_roots
from kontext.data import CatalogDataService
from kontext.engine.storage.duckdb_storage import DuckDBStorageManager
from kontext.schema import (
    CatalogSourceKind,
    DataColumn,
    DataTable,
)
from kontext.storage import get_storage_config

from .catalog_loader import CatalogLoader, LoadedCatalog

_UNSUPPORTED_FEDERATION_MESSAGE = "Unsupported DuckDB federation provider"


def get_duckdb_extensions_path() -> str | None:
    """
    Get the path to the DuckDB extensions directory.

    Uses the KONTEXT_EXTENSIONS_DIR environment variable set by function_app.py.

    Returns:
        Path to the extensions directory, or None if not found
    """
    extensions_path = os.environ.get(DatabaseEnvVars.EXTENSIONS_DIR)
    if extensions_path and os.path.exists(extensions_path):
        return os.path.abspath(extensions_path)

    return None


_PLAN_OPERATOR_PATTERN = re.compile(r"[│|]\s*([A-Z][A-Z_0-9]{2,})\s*[│|]")
# DuckDB >= 2.0 renders operator names as title-case headings between box
# corners (``╭─ Create Table ─╮``, ``╭─ Batch Insert ──────╮``). Only the
# heading rows carry ``╭─``; attribute rows and legacy 1.x plans do not.
_PLAN_TITLE_PATTERN = re.compile(r"╭─\s*([A-Za-z0-9 _]+?)\s*─")


def _to_json_value(value: Any) -> Any:
    """Coerce a DuckDB result value into a JSON-serializable value."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    return str(value)


def _explain_plan_operators(connection: duckdb.DuckDBPyConnection, sql: str) -> set[str]:
    """Return the physical-plan operators DuckDB binds/plans *sql* to.

    ``EXPLAIN`` binds and plans a statement without executing it, so this is a
    side-effect-free way to inspect a statement before running it.

    Both plan renderings are handled: DuckDB <= 1.x prints ALL_CAPS operator
    tokens inside table borders (``CREATE_TABLE``, ``BATCH_COPY_TO_FILE``),
    while DuckDB >= 2.0 prints title-case headings (``Create Table``,
    ``Batch Insert``) that are normalized into the same token space.
    """
    row = connection.execute(f"EXPLAIN {sql}").fetchone()
    plan = str(row[-1]) if row else ""
    operators = set(_PLAN_OPERATOR_PATTERN.findall(plan))
    operators |= {
        title.strip().upper().replace(" ", "_") for title in _PLAN_TITLE_PATTERN.findall(plan)
    }
    return operators


def _matched_write_operators(operators: set[str]) -> set[str]:
    """Return which write operators occur in *operators* (word-boundary aware).

    Plan tokens are often prefixed variants of a write operator: DuckDB 1.x
    emits ``BATCH_INSERT`` for an INSERT and ``CREATE_TABLE_AS`` for a
    CREATE-TABLE-AS-SELECT, and exact set intersection misses both. Matching
    on underscore-delimited boundaries keeps reads like ``SEQ_SCAN`` from
    matching while catching every prefixed write operator.
    """
    matched: set[str] = set()
    for operator in operators:
        bounded = f"_{operator}_"
        for write_operator in QueryConstants.DUCKDB_WRITE_PLAN_OPERATORS:
            if f"_{write_operator}_" in bounded:
                matched.add(write_operator)
    return matched


def _unique_column_names(columns: Sequence[DataColumn]) -> list[str]:
    """Return column names made safe and unique for a DuckDB table."""
    seen: set[str] = set()
    names: list[str] = []
    for index, column in enumerate(columns):
        base = re.sub(r"\s+", "_", (column.name or "").strip()) or f"column_{index + 1}"
        candidate = base
        suffix = 2
        while candidate in seen:
            candidate = f"{base}_{suffix}"
            suffix += 1
        seen.add(candidate)
        names.append(candidate)
    return names


def _build_working_arrow_table(working_table: WorkingTable) -> pa.Table | None:
    """Convert a working table's rows into an Arrow table DuckDB can register."""
    if not working_table.columns:
        return None
    names = _unique_column_names(working_table.columns)
    arrays: list[pa.Array] = []
    for column_index in range(len(names)):
        values = [
            row[column_index] if column_index < len(row) else None for row in working_table.rows
        ]
        try:
            arrays.append(pa.array(values))
        except Exception:
            # Fall back to string values for columns pyarrow cannot infer
            # (for example nested objects); DuckDB accepts the text form.
            arrays.append(
                pa.array(
                    [None if value is None else str(value) for value in values],
                    type=pa.string(),
                )
            )
    return pa.Table.from_arrays(arrays, names=names)


class SessionConfig(KontextBaseModel):
    """Configuration for a DuckDB query session."""

    project_id: str
    user_id: str | None = (
        None  # User who created/owns this session (can be null for system operations)
    )
    session_id: str | None = None  # Optional - will be generated if not provided
    session_name: str | None = None  # Optional explicit session name
    shadow: bool = False  # Validation only mode (no storage access)

    def model_post_init(self, __context):
        if not self.session_id:
            self.session_id = str(uuid.uuid4())

    @property
    def effective_session_name(self) -> str:
        # If no session name is provided, default to a truncated 8-char session ID.
        if self.session_name:
            return self.session_name

        # session_id is guaranteed to be set in model_post_init,
        # but we use a fallback for type safety
        sid = str(self.session_id) if self.session_id else "unknown"
        return f"Session {sid[:8]}"


class DuckDBQueryEngine:
    """
    DuckDB Query Engine for Kontext Data Lake

    Uses the API client services for all external data access.
    Designed to run in job worker processes with async session initialization.
    """

    def __init__(
        self,
        config: SessionConfig,
        *,
        runtime_provider: QueryRuntimeProviderProtocol | None = None,
        query_session_service: QuerySessionServiceProtocol | None = None,
        working_tables: Sequence[WorkingTable] = (),
    ):
        """
        Initialize DuckDB query engine with service dependencies.

        Args:
            config: Session configuration
            runtime_provider: Runtime provider for required dependencies
            query_session_service: Optional query session service override
            working_tables: Chat working tables to expose under ``workspace``
        """
        self.config = config
        self._working_tables = tuple(working_tables)

        if runtime_provider is not None:
            try:
                if query_session_service is None:
                    query_session_service = runtime_provider.get_query_session_service()
            except NotImplementedError as exc:
                raise RuntimeError("Query session service is not supported by provider") from exc
            if query_session_service is None:
                raise RuntimeError("Query session service is not available")
        else:
            if query_session_service is None:
                raise RuntimeError(
                    "DuckDBQueryEngine requires a runtime_provider or explicit "
                    "query_session_service."
                )

        self._query_session_service = query_session_service
        self._runtime_provider = runtime_provider

        self.logger = logging.getLogger(f"engine.duckdb.{config.effective_session_name}")
        # Serializes access to the DuckDB connection. The lock is created
        # lazily so the engine can be constructed outside an event loop.
        self._execution_lock: asyncio.Lock | None = None
        # Blocking calls currently running in executor threads (see
        # ``_run_blocking``). Disposal drains them briefly before closing the
        # connection, because a query abandoned by a timeout keeps using the
        # connection from its orphaned thread.
        self._inflight_blocking: set[asyncio.Future[Any]] = set()
        self.connection: duckdb.DuckDBPyConnection | None = None
        self.attached_catalogs: list[LoadedCatalog] = []
        self.created_at: datetime | None = None
        self.is_initialized = False
        self.total_objects_loaded = 0
        self.catalog_revision: str | None = None

        # Initialize storage configuration and secret manager
        self._storage_config = get_storage_config()
        self._storage_manager = DuckDBStorageManager(self._storage_config)
        self._secret_name: str | None = None  # Will be set when secret is created

        self.catalog_loader = CatalogLoader(
            project_id=self.config.project_id,
            logger=self.logger,
        )
        self._catalog_data_service = CatalogDataService(self.config.project_id)

    async def _run_blocking(self, fn, *args, **kwargs):
        """Run a *blocking* DuckDB call off the event loop.

        DuckDB is synchronous; running it inline would stall the server event
        loop. ``asyncio.to_thread`` keeps the loop responsive.

        The executor future is tracked so :meth:`dispose` can wait for calls
        that outlive their awaitable (a cancelled waiter cannot stop the
        thread once the call is in flight).
        """
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(None, functools.partial(fn, *args, **kwargs))
        self._inflight_blocking.add(future)
        future.add_done_callback(self._inflight_blocking.discard)
        return await future

    async def interrupt(self) -> None:
        """Best-effort stop for an in-flight query.

        ``DuckDBPyConnection.interrupt`` is documented as safe to call from
        another thread while a query runs, which is exactly the state after a
        timeout cancellation: the query still runs in its executor thread and
        must be made to finish before the connection is closed.
        """
        connection = self.connection
        if connection is None:
            return
        try:
            connection.interrupt()
        except Exception as exc:  # pragma: no cover - duckdb-internal failure
            self.logger.debug("Interrupting in-flight DuckDB query failed: %s", exc)

    async def dispose(self) -> None:
        """Release the engine connection.

        Waits briefly for in-flight blocking calls to unwind (typically right
        after an :meth:`interrupt`) so the connection is never closed while an
        executor thread is still using it.
        """
        pending = {future for future in self._inflight_blocking if not future.done()}
        if pending:
            try:
                async with asyncio.timeout(5.0):
                    await asyncio.gather(*pending, return_exceptions=True)
            except TimeoutError:
                self.logger.warning(
                    "Disposing DuckDB session with %d in-flight call(s) still running; "
                    "closing the connection anyway.",
                    len(pending),
                )
        self._inflight_blocking.clear()
        self.close_session()

    def _get_execution_lock(self) -> asyncio.Lock:
        if self._execution_lock is None:
            self._execution_lock = asyncio.Lock()
        return self._execution_lock

    async def create_session(self, skip_registration: bool = False) -> None:
        """
        Create and initialize the in-memory DuckDB query session.

        Args:
            skip_registration: If True, skip registering the session in the
                             database. Use this when the session already exists
                             and you only want to initialize the DuckDB connection.

        Steps:
        1. Register the session in the database (unless skip_registration=True)
        2. Load catalog metadata for all ready data sources
        3. Create the in-memory DuckDB connection
        4. Set up storage access (skipped for shadow sessions)
        5. Attach lakehouse, federated, and workspace catalogs
        6. Stamp the composite catalog revision
        """
        try:
            session_type = "shadow" if self.config.shadow else "live"
            session_action = "Re-initializing" if skip_registration else "Creating"
            self.logger.info(
                f"{session_action} {session_type} DuckDB session: "
                f"{self.config.effective_session_name}"
            )
            self.created_at = datetime.now(UTC)

            # Step 1: Register the session in the database (unless skipped or shadow)
            if not skip_registration and not self.config.shadow:
                await self._register_session()

            # Step 2: Load the data-source scope for every ready connection
            await self._load_project_catalog()

            # Step 3: Create DuckDB connection (blocking; off the event loop)
            await self._run_blocking(self._create_duckdb_connection)

            # Step 4: Set up cloud storage access (skip for shadow)
            if not self.config.shadow:
                await self._setup_storage_access()

            # Step 5: Attach every catalog
            await self._attach_data_sources()

            # Step 6: Record the catalog revision this session materialized.
            # Best-effort: a failure here only means reuse falls back to the
            # deletion-flag invalidation path, never a broken session.
            if not self.config.shadow:
                await self._stamp_catalog_revision()

            self.is_initialized = True
            action_completed = "re-initialized" if skip_registration else "initialized"
            self.logger.info(
                "Session %s %s successfully with %d data source(s) and %d total objects",
                self.config.effective_session_name,
                action_completed,
                len(self.attached_catalogs),
                self.total_objects_loaded,
            )

        except Exception as e:
            self.logger.error(f"Failed to create session {self.config.effective_session_name}: {e}")
            if self.connection:
                self.connection.close()
            raise

    async def _register_session(self) -> None:
        """Register the query session via the API"""
        try:
            session_id, _ = await self._query_session_service.create_query_session(
                project_id=self.config.project_id,
                session_name=self.config.session_name
                or f"Session {str(self.config.session_id)[:8]}",
            )

            # Update the session ID to match the returned session ID
            self.config.session_id = session_id
            self.logger.info(f"Session registered with ID: {session_id}")

        except Exception as e:
            self.logger.error(f"Failed to register session: {e}")
            raise

    async def _load_project_catalog(self) -> None:
        """Load every ready federated data source for session bootstrap."""
        self.logger.info("Loading project catalogs for project %s", self.config.project_id)
        if self._runtime_provider is not None:
            catalog_service = self._runtime_provider.get_catalog_service()
            if catalog_service is not None:
                await catalog_service.ensure_default_internal_connection()

        result = await self.catalog_loader.load_project_catalog()
        self.attached_catalogs = result.catalogs
        self.total_objects_loaded = result.total_entities
        self.catalog_revision = result.revision

    async def _stamp_catalog_revision(self) -> None:
        """Persist the catalog revision this session materialized.

        Best-effort: a missing revision only degrades reuse to rebuilding the
        session, so callers treat failure as non-fatal.
        """
        if not self.config.session_id or self.config.shadow:
            return
        revision = self.catalog_revision
        if not revision:
            return
        try:
            await self._query_session_service.set_catalog_revision(
                str(self.config.session_id), revision
            )
        except Exception as exc:
            self.logger.debug("Failed to persist catalog revision: %s", exc)

    def _install_storage_extension(self) -> None:
        """Install and verify storage extension for DuckDB based on provider"""
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")

        # Use the unified storage module for extension setup
        extensions_path = get_duckdb_extensions_path()
        self._storage_manager.setup_extension(self.connection, extensions_path)

    def _install_iceberg_extension(self) -> None:
        """Install and load DuckDB Iceberg support when available."""
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")
        try:
            self.connection.execute("INSTALL iceberg")
            self.connection.execute("LOAD iceberg")
            self.logger.info("DuckDB Iceberg extension loaded")
        except Exception as exc:
            self.logger.warning("Failed to load DuckDB Iceberg extension: %s", exc)

    def _create_duckdb_connection(self) -> None:
        """Create the in-memory DuckDB connection."""
        # Get standard DuckDB configuration (extension_directory, home_directory)
        duckdb_config = get_duckdb_config()

        self.connection = duckdb.connect(":memory:", config=duckdb_config)
        self.logger.info("Created in-memory DuckDB session")

        # Apply common configuration (threads, memory, spill directory)
        configure_duckdb_engine(self.connection)

        # Install storage extension (none for local filesystem)
        self._install_storage_extension()
        self._install_iceberg_extension()

        self.logger.info(
            "DuckDB connection created for session %s",
            self.config.effective_session_name,
        )

    async def _setup_storage_access(self) -> None:
        """
        Set up local storage access in DuckDB.

        Uses the unified storage module; local filesystem storage requires no
        provider-specific secrets.
        """
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")

        # Create project-scoped secret using the unified storage module
        self._secret_name = self._storage_manager.create_secret(
            self.connection, self.config.project_id
        )

        if self._secret_name:
            self.logger.info(
                "Storage secret '%s' created for provider '%s'",
                self._secret_name,
                self._storage_config.provider.value,
            )
        else:
            self.logger.info(
                "No storage secret required for provider '%s'",
                self._storage_config.provider.value,
            )

    async def _attach_data_sources(self) -> None:
        """Attach the lakehouse, federated sources, and workspace catalogs."""
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")

        for catalog in self.attached_catalogs:
            if catalog.is_lakehouse:
                await self._attach_lakehouse_catalog(catalog)
            else:
                await self._attach_federated_catalog(catalog)

        await self._attach_workspace_catalog()

    def _attached_catalog_names(self) -> set[str]:
        if not self.connection:
            return set()
        try:
            return {
                str(row[0])
                for row in self.connection.execute(
                    "SELECT database_name FROM duckdb_databases()"
                ).fetchall()
            }
        except Exception:
            return set()

    def _ensure_memory_catalog(self, alias: str) -> None:
        """Attach an in-memory DuckDB catalog under *alias* if missing."""
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")
        if alias in self._attached_catalog_names():
            return
        self.connection.execute(f"ATTACH ':memory:' AS {self._quote_identifier(alias)}")

    async def _attach_lakehouse_catalog(self, catalog_scope: LoadedCatalog) -> None:
        """Attach the lakehouse as the ``lakehouse`` catalog with Iceberg views."""
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")

        self._ensure_memory_catalog(LAKEHOUSE_CATALOG)
        catalog = self._quote_identifier(LAKEHOUSE_CATALOG)
        successful_views = 0
        failed_views = 0
        for namespace_name, entities in catalog_scope.entities_by_namespace.items():
            schema = self._quote_identifier(namespace_name)
            async with self._get_execution_lock():
                await self._run_blocking(
                    self.connection.execute,
                    f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}",
                )
            for detail in entities:
                metadata_location = str(
                    (detail.entity.metadata or {}).get("metadataLocation") or ""
                )
                if not metadata_location:
                    failed_views += 1
                    self.logger.warning(
                        "Skipping lakehouse entity %s.%s because metadataLocation is missing",
                        namespace_name,
                        detail.entity.entity_name,
                    )
                    continue

                escaped_metadata_location = metadata_location.replace("'", "''")
                entity = self._quote_identifier(detail.entity.entity_name)
                sql = (
                    f"CREATE OR REPLACE VIEW {catalog}.{schema}.{entity} AS "
                    f"SELECT * FROM iceberg_scan('{escaped_metadata_location}')"
                )
                try:
                    async with self._get_execution_lock():
                        await self._run_blocking(self.connection.execute, sql)
                    successful_views += 1
                except Exception as exc:
                    failed_views += 1
                    self.logger.error(
                        "Failed to register lakehouse view %s.%s: %s",
                        namespace_name,
                        detail.entity.entity_name,
                        exc,
                    )

        self.logger.info(
            "Lakehouse catalog attached: %d views created, %d failed",
            successful_views,
            failed_views,
        )

    async def _attach_workspace_catalog(self) -> None:
        """Attach the ephemeral ``workspace`` catalog and register working tables."""
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")
        self._ensure_memory_catalog(WORKSPACE_CATALOG)
        for working_table in self._working_tables:
            await self._register_working_table(working_table)

    async def _register_working_table(self, working_table: WorkingTable) -> None:
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")
        arrow_table = _build_working_arrow_table(working_table)
        if arrow_table is None:
            self.logger.debug(
                "Skipping working table %s because it has no columns", working_table.name
            )
            return

        staged_name = f"__kontext_working_{working_table.name}"
        target = (
            f"{self._quote_identifier(WORKSPACE_CATALOG)}.main."
            f"{self._quote_identifier(working_table.name)}"
        )
        try:
            async with self._get_execution_lock():
                await self._run_blocking(self.connection.register, staged_name, arrow_table)
                try:
                    await self._run_blocking(
                        self.connection.execute,
                        f"CREATE OR REPLACE TABLE {target} AS "
                        f"SELECT * FROM {self._quote_identifier(staged_name)}",
                    )
                finally:
                    self.connection.unregister(staged_name)
        except Exception as exc:
            self.logger.warning(
                "Failed to register working table %s in workspace: %s", working_table.name, exc
            )
        else:
            self.logger.info(
                "Registered working table %s (%d rows)",
                working_table.name,
                len(working_table.rows),
            )

    async def _attach_federated_catalog(self, catalog_scope: LoadedCatalog) -> None:
        """Attach one DuckDB-federated connection directly under its alias."""
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")
        connection = catalog_scope.connection
        provider_kind = connection.provider_kind
        alias = self._quote_identifier(catalog_scope.alias)
        secret_value = await self._catalog_data_service.get_connection_secret_async(
            connection.id or ""
        )

        if provider_kind == CatalogSourceKind.DUCKDBEXTERNAL:
            if not connection.config.database_path:
                raise ValueError("DuckDB federated connections require config.databasePath")
            db_file = ensure_within_allowed_roots(connection.config.database_path)
            db_path = self._escape_sql_string(str(db_file))
            sql = f"ATTACH '{db_path}' AS {alias} (READ_ONLY)"
        elif provider_kind == CatalogSourceKind.SQLITEEXTERNAL:
            self._install_database_extension("sqlite")
            if not connection.config.database_path:
                raise ValueError("SQLite federated connections require config.databasePath")
            db_file = ensure_within_allowed_roots(connection.config.database_path)
            db_path = self._escape_sql_string(str(db_file))
            sql = f"ATTACH '{db_path}' AS {alias} (TYPE sqlite)"
        elif provider_kind == CatalogSourceKind.POSTGRESQLEXTERNAL:
            self._install_database_extension("postgres")
            config = connection.config
            if not config.host or not config.database_name:
                raise ValueError("PostgreSQL federated connections require host and databaseName")
            secret_name = self._quote_identifier(self._federated_secret_name(catalog_scope))
            secret_parts = [
                "TYPE postgres",
                f"HOST '{self._escape_sql_string(config.host)}'",
                f"PORT {int(config.port or 5432)}",
                f"DATABASE '{self._escape_sql_string(config.database_name)}'",
            ]
            if config.username:
                secret_parts.append(f"USER '{self._escape_sql_string(config.username)}'")
            if secret_value:
                secret_parts.append(f"PASSWORD '{self._escape_sql_string(secret_value)}'")
            await self._run_blocking(
                self.connection.execute,
                f"CREATE OR REPLACE SECRET {secret_name} ({', '.join(secret_parts)})",
            )
            sql = f"ATTACH '' AS {alias} (TYPE postgres, SECRET {secret_name})"
        elif provider_kind == CatalogSourceKind.MYSQLEXTERNAL:
            self._install_database_extension("mysql")
            config = connection.config
            if not config.host or not config.database_name:
                raise ValueError("MySQL federated connections require host and databaseName")
            secret_name = self._quote_identifier(self._federated_secret_name(catalog_scope))
            secret_parts = [
                "TYPE mysql",
                f"HOST '{self._escape_sql_string(config.host)}'",
                f"PORT {int(config.port or 3306)}",
                f"DATABASE '{self._escape_sql_string(config.database_name)}'",
            ]
            if config.username:
                secret_parts.append(f"USER '{self._escape_sql_string(config.username)}'")
            if secret_value:
                secret_parts.append(f"PASSWORD '{self._escape_sql_string(secret_value)}'")
            await self._run_blocking(
                self.connection.execute,
                f"CREATE OR REPLACE SECRET {secret_name} ({', '.join(secret_parts)})",
            )
            sql = f"ATTACH '' AS {alias} (TYPE mysql, SECRET {secret_name})"
        else:
            raise ValueError(f"{_UNSUPPORTED_FEDERATION_MESSAGE}: {provider_kind}")

        self.logger.info(
            "Attaching federated catalog %s using provider %s", catalog_scope.alias, provider_kind
        )
        try:
            async with self._get_execution_lock():
                await self._run_blocking(self.connection.execute, sql)
        except Exception as exc:
            raise RuntimeError(
                f"Failed to attach data source '{catalog_scope.alias}' "
                f"({connection.display_name}): {exc}"
            ) from exc

    def _install_database_extension(self, extension_name: str) -> None:
        if not self.connection:
            raise ValueError("DuckDB connection not initialized")
        self.connection.execute(f"INSTALL {extension_name}")
        self.connection.execute(f"LOAD {extension_name}")

    def _escape_sql_string(self, value: str) -> str:
        return value.replace("'", "''")

    def _quote_identifier(self, value: str) -> str:
        return f'"{value.replace(chr(34), chr(34) * 2)}"'

    def _federated_secret_name(self, catalog_scope: LoadedCatalog) -> str:
        return f"kontext_{catalog_scope.alias}"

    async def execute_query(
        self, sql: str, params: dict[str, Any] | None = None
    ) -> duckdb.DuckDBPyRelation:
        """
        Execute a SQL query against the session

        Args:
            sql: SQL query to execute
            params: Optional query parameters

        Returns:
            duckdb.DuckDBPyRelation:
                Query result as a DuckDB relation with type information

        Raises:
            ValueError: If session is not initialized
            Exception: If query execution fails
        """
        if not self.is_initialized or not self.connection:
            raise ValueError("Session is not initialized")

        try:
            sql = normalize_read_only_sql(sql)
            self.logger.info(f"Executing query: {sql[:100]}...")
            # Use sql() method to get a relation object with full type information.
            # Serialize access: DuckDB connections are not safe for concurrent
            # use, and the call is blocking so it must run off the event loop.
            async with self._get_execution_lock():
                relation = await self._run_blocking(self.connection.sql, sql, params=params)
            self.logger.info(
                f"Query executed successfully, returned relation with "
                f"{len(relation.columns)} columns"
            )
            return relation

        except Exception as e:
            self.logger.error(f"Query execution failed: {e}")
            raise

    async def connect(self) -> None:
        """Initialize the DuckDB connection (implementing QueryExecutionEngineProtocol)."""
        # Use re-initialization if session_id is already set
        await self.create_session(skip_registration=bool(self.config.session_id))

    async def validate_sql(self, sql: str) -> tuple[bool, str | None]:
        """
        Validate SQL without executing it (implementing QueryExecutionEngineProtocol).

        Uses ``EXPLAIN`` to bind and plan the statement, which surfaces syntax,
        binder, and catalog errors without running the query. Statements whose
        plan contains a write/mutation operator are rejected so validation can
        never alter session or external state.
        """
        if not self.is_initialized or not self.connection:
            raise ValueError("Session is not initialized")

        try:
            reject_filesystem_sql(sql)
            async with self._get_execution_lock():
                operators = await self._run_blocking(_explain_plan_operators, self.connection, sql)
        except Exception as e:
            return False, str(e)

        blocked = _matched_write_operators(operators)
        if blocked:
            blocked = ", ".join(sorted(blocked))
            return False, f"Validation only permits read-only statements (found: {blocked})."
        return True, None

    async def fetch_data_table(
        self, sql: str, params: dict[str, Any] | None = None, max_rows: int = 1000
    ) -> DataTable:
        """
        Execute a SQL query and return the result as a standardized DataTable.

        The fetch is bounded *in the query plan* via ``LIMIT max_rows + 1`` so
        large result sets are never fully materialized in memory.
        """
        if not self.is_initialized or not self.connection:
            raise ValueError("Session is not initialized")

        sql = normalize_read_only_sql(sql)

        # Fetch one extra row to detect truncation without scanning everything.
        async with self._get_execution_lock():
            relation = await self._run_blocking(self.connection.sql, sql, params=params)
            try:
                column_names = relation.columns
                column_types = relation.types

                if not column_names:
                    # For non-SELECT statements (DDL, DML) that don't return columns
                    return DataTable(columns=[], rows=[], row_count=0)

                columns = [
                    DataColumn(name=str(name), type=str(duckdb_type), is_nullable=True)
                    for name, duckdb_type in zip(column_names, column_types, strict=True)
                ]

                bounded = relation.limit(max_rows + 1)
                try:
                    rows = await self._run_blocking(bounded.fetchall)
                finally:
                    close = getattr(bounded, "close", None)
                    if callable(close):
                        close()
            finally:
                close = getattr(relation, "close", None)
                if callable(close):
                    close()

        has_more = len(rows) > max_rows
        if has_more:
            rows = rows[:max_rows]
            self.logger.info("Result truncated to %d of more rows for data table", max_rows)

        json_serializable_rows = [[_to_json_value(value) for value in row] for row in rows]

        return DataTable(
            columns=columns,
            rows=json_serializable_rows,
            row_count=len(json_serializable_rows),
        )

    def close_session(self) -> None:
        """Close the DuckDB session and cleanup resources"""
        if self.connection:
            # Drop the storage secret if one was created
            if self._secret_name:
                self._storage_manager.drop_secret(self.connection, self._secret_name)

            self.connection.close()
            self.connection = None
            self.is_initialized = False

        self.logger.info(f"Session {self.config.effective_session_name} closed")

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - ensure session is closed"""
        self.close_session()
