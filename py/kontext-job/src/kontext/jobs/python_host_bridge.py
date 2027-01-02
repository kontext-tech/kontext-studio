"""Host bridge shared by managed Python execution jobs.

The bridge serves kernel host calls (``execute_sql``, ``save_table``) for both
session scripts and notebook blocks. Origin and actor are parameters so the
same implementation stamps the right provenance on either path:

* session scripts -> ``agent_python`` (or the requesting actor);
* notebook blocks -> ``notebook_run`` with the block id.

Notebook bridges are constructed without ``query_parameters``, which disables
``execute_sql`` (the portable-code contract) while keeping ``save_table``.
"""

from __future__ import annotations

import base64
import inspect
import io
from contextlib import suppress
from typing import Any, Protocol
from uuid import UUID

from kontext.common.catalog.catalog_aliases import (
    resolve_data_source_reference,
    resolve_data_source_scopes,
)
from kontext.common.python_execution.runner import PythonRunnerHostBridgeProtocol
from kontext.common.query.engine import QueryEngineRequest, QueryEngineType, WorkingTable
from kontext.common.query.sql_safety import normalize_read_only_sql
from kontext.jobs.job_context import JobContext
from kontext.jobs.working_table_hydration import load_chat_working_tables
from kontext.schema import (
    ArtifactOrigin,
    ArtifactProvenance,
    ArtifactType,
    DataTable,
    TriggerActorModel,
)

_PYTHON_SQL_MAX_ROWS = 5_000
_SAVE_TABLE_MAX_ROWS = 200_000
_SAVE_TABLE_MAX_PARQUET_BYTES = 48 * 1024 * 1024


class _QueryHostContext(Protocol):
    """Query-scope fields the bridge needs to serve ``execute_sql``."""

    query_session_id: str | None
    working_table_ids: list[str] | None


class ManagedPythonBridge(PythonRunnerHostBridgeProtocol):
    """Serve kernel host calls for one managed Python execution."""

    def __init__(
        self,
        *,
        context: JobContext,
        chat_session_id: str | None,
        origin: ArtifactOrigin,
        triggered_by: TriggerActorModel | None,
        block_id: str | None = None,
        query_parameters: _QueryHostContext | None = None,
    ) -> None:
        self._context = context
        self._chat_session_id = chat_session_id
        self._origin = origin
        self._triggered_by = triggered_by
        self._block_id = block_id
        self._query_parameters = query_parameters
        self._saved_tables: list[dict[str, Any]] = []

    @property
    def saved_tables(self) -> list[dict[str, Any]]:
        """Tables materialized via ``save_table`` during this run, in save order."""
        return list(self._saved_tables)

    def provenance(self) -> ArtifactProvenance:
        """Run-level provenance for artifacts produced by this execution.

        The job payloads embed this on the result envelope, and ``save_table``
        uses it (plus the table title) for each materialized table, so both
        surfaces stamp the same origin/actor/run/block identity.
        """
        # The schema's id fields are strict strings; JobContext may carry a
        # UUID (or a test double), so normalize here instead of leaking a
        # validation error into the job result.
        run_id = self._context.job_run_id
        execution_run_id = str(run_id) if isinstance(run_id, UUID | str) and run_id else None
        return ArtifactProvenance(
            origin=self._origin,
            created_by=self._triggered_by,
            execution_run_id=execution_run_id,
            chat_session_id=self._chat_session_id,
            block_id=self._block_id,
        )

    async def execute_sql(
        self, sql: str, title: str | None = None, connection: str | None = None
    ) -> DataTable:
        parameters = self._query_parameters
        if parameters is None:
            raise ValueError(
                "SQL execution is not available in notebook block execution. "
                "Keep notebook code portable: load data with "
                "`await kontext.load_data(...)` and use the SQL tool for query work."
            )

        normalized_sql = normalize_read_only_sql(sql)
        query_session_service = self._context.get_query_session_service()
        runtime_provider = self._context.get_runtime_provider()
        project_id = str(self._context.project_id)

        target_connection_id: str | None = None
        working_tables: tuple[WorkingTable, ...] = ()
        if connection:
            catalog_service = self._context.get_catalog_service()
            scopes = resolve_data_source_scopes(await catalog_service.list_connections())
            target = resolve_data_source_reference(scopes, connection)
            if target.is_native_pushdown:
                target_connection_id = target.connection_id
                engine_type = target.engine_type
            else:
                engine_type = QueryEngineType("DuckDB")
        else:
            engine_type = QueryEngineType("DuckDB")

        effective_session_id: str | None = None
        if target_connection_id is None:
            effective_session_id = await query_session_service.get_or_create_session(
                project_id=project_id,
                session_id=parameters.query_session_id,
                session_name="Managed Python SQL",
            )
            chat_session_service = runtime_provider.get_chat_session_service()
            working_tables = await load_chat_working_tables(
                project_id=project_id,
                chat_session_id=self._chat_session_id,
                chat_session_service=chat_session_service,
                file_service=self._context.get_file_service(),
                working_table_ids=parameters.working_table_ids,
            )

        engine = runtime_provider.get_query_execution_engine(
            engine_type,
            request=QueryEngineRequest(
                project_id=project_id,
                session_id=effective_session_id,
                target_connection_id=target_connection_id,
                working_tables=working_tables,
            ),
            query_session_service=query_session_service,
        )
        if engine is None:
            raise RuntimeError(
                "Query execution engine is not available for managed Python SQL execution."
            )

        await self._context.log_info(
            "Executing managed Python SQL query",
            {
                "Title": title,
                "QuerySessionId": effective_session_id,
                "EngineType": engine_type.value,
                "TargetConnectionId": target_connection_id,
            },
        )

        await engine.connect()
        try:
            is_valid, error_message = await engine.validate_sql(normalized_sql)
            if not is_valid:
                raise ValueError(error_message or "SQL validation failed.")

            table = await engine.fetch_data_table(
                normalized_sql,
                max_rows=_PYTHON_SQL_MAX_ROWS + 1,
            )
        finally:
            await engine.dispose()

        if (table.row_count or 0) > _PYTHON_SQL_MAX_ROWS:
            raise ValueError(
                "Managed Python SQL queries may return at most "
                f"{_PYTHON_SQL_MAX_ROWS} rows. Add a tighter `LIMIT` or use "
                "the SQL tool "
                "to create a durable reusable `data_id` first."
            )

        return table

    async def save_table(self, content: dict[str, Any]) -> dict[str, Any]:
        """Materialize a kernel-side table as a durable data-table artifact.

        Kernel code hands over base64-encoded Parquet bytes (see the kernel
        adapter); the file service materializes them without a full decode,
        then the artifact is linked to the chat session so it appears in the
        session's artifact panel.
        """
        import pyarrow.parquet as parquet

        encoded = content.get("data") if isinstance(content, dict) else None
        if not isinstance(encoded, str) or not encoded:
            raise ValueError("save_table requires a table payload.")
        raw = base64.b64decode(encoded)
        if len(raw) > _SAVE_TABLE_MAX_PARQUET_BYTES:
            raise ValueError(
                "save_table payloads may be at most "
                f"{_SAVE_TABLE_MAX_PARQUET_BYTES // (1024 * 1024)} MiB of "
                "serialized table data. Save a sampled or narrowed frame."
            )

        title = content.get("title") if isinstance(content, dict) else None
        effective_title = str(title).strip() if title and str(title).strip() else "Python Result"

        # Read only the footer here: the row store and preview are built by the
        # file service from the original bytes, so large frames never round-trip
        # through row objects.
        reader = parquet.ParquetFile(io.BytesIO(raw))
        total_rows = int(reader.metadata.num_rows)
        if total_rows > _SAVE_TABLE_MAX_ROWS:
            raise ValueError(
                f"save_table supports at most {_SAVE_TABLE_MAX_ROWS} rows; "
                f"the frame has {total_rows}. Save a sampled frame instead."
            )

        file_service = self._context.get_file_service()
        if file_service is None:
            raise RuntimeError(
                "File service is not available in this execution context; "
                "save_table cannot materialize durable tables."
            )

        provenance = self.provenance()
        materialized_id = await file_service.materialize_parquet_inline_data(
            project_id=self._context.project_id or "",
            parquet_bytes=raw,
            name=effective_title,
            chat_session_id=self._chat_session_id,
            sql=None,
            provenance=provenance,
        )
        if not materialized_id:
            raise RuntimeError("save_table could not materialize a durable data table.")

        promote = getattr(file_service, "promote_workspace_data_table", None)
        if inspect.iscoroutinefunction(promote):
            materialized_id = await promote(
                project_id=self._context.project_id or "",
                file_id=materialized_id,
            )

        self._saved_tables.append(
            {
                "dataTableId": materialized_id,
                "rowCount": total_rows,
                "title": effective_title,
            }
        )
        await self._link_saved_table(
            artifact_id=materialized_id,
            title=effective_title,
            provenance=provenance,
        )
        await self._context.log_info(
            "Managed Python saved a data table",
            {
                "DataTableId": materialized_id,
                "Title": effective_title,
                "RowCount": total_rows,
                "Origin": str(self._origin),
            },
        )
        return {
            "dataTableId": materialized_id,
            "rowCount": total_rows,
            "title": effective_title,
        }

    async def _link_saved_table(
        self, *, artifact_id: str, title: str, provenance: ArtifactProvenance
    ) -> None:
        """Link the saved table to the chat session artifact panel, best-effort."""
        chat_session_id = self._chat_session_id
        if not chat_session_id:
            return
        try:
            chat_session_service = self._context.get_runtime_provider().get_chat_session_service()
        except Exception:
            chat_session_service = None
        if chat_session_service is None:
            return

        with suppress(Exception):
            await chat_session_service.upsert_artifact(
                session_id=chat_session_id,
                artifact_id=artifact_id,
                artifact_type=ArtifactType.DATATABLE,
                title=title,
                meta={"provenance": provenance.model_dump(by_alias=True, exclude_none=True)},
            )
