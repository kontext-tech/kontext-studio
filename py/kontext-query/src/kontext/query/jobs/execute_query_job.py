"""
Execute Query Job

Executes a single SQL statement against the chat's federated DuckDB session
(lakehouse plus all federated data sources) or a native-pushdown target
connection. Optionally stores results as a file.
"""

import asyncio
import logging
import time
from uuid import UUID

from pydantic import Field, field_validator

from kontext.auth import JobPermissions, QuerySessionPermissions
from kontext.common.artifacts.provenance import build_data_identity_key
from kontext.common.catalog.connector_specs import resolve_query_engine_type_for_connection
from kontext.common.constants import QueryConstants
from kontext.common.query.engine import QueryEngineRequest
from kontext.common.query.result_materialization import should_persist_result
from kontext.common.query.session_locks import session_execution_lock
from kontext.jobs.base import BaseJobParams, BasePythonJob
from kontext.jobs.decorators import job
from kontext.jobs.job_context import JobContext
from kontext.jobs.job_result import JobResult
from kontext.jobs.working_table_hydration import load_chat_working_tables
from kontext.query.engine_factory import resolve_engine_for_session
from kontext.schema import (
    ArtifactOrigin,
    ArtifactProvenance,
    JobCategory,
    QueryEngineType,
    QueryResponse,
    QuerySessionStatus,
)

logger = logging.getLogger(__name__)


class ExecuteQueryParams(BaseJobParams):
    """Parameters for executing SQL queries in query sessions."""

    sql: str = Field(..., description="SQL query to execute")
    session_id: str | None = Field(
        default=None, description="Existing session ID to use (optional)"
    )
    target_connection_id: str | None = Field(
        default=None,
        description="Native-pushdown connection ID to query instead of the federated session",
    )
    working_table_ids: list[str] | None = Field(
        default=None,
        description="Unpublished working-table artifact IDs to expose in the workspace catalog",
    )
    query_timeout_seconds: int = Field(
        default=300,
        ge=1,
        le=3600,
        description="Query execution timeout in seconds (default: 300)",
    )
    store_result_as_resource: bool = Field(
        default=False, description="Store results as a file (default: False)"
    )
    store_result_threshold_rows: int | None = Field(
        default=None,
        description=("Threshold row count to automatically store results as a file"),
    )
    store_result_name: str | None = Field(
        default=None,
        description="Optional name to use when storing query results as file",
    )
    existing_data_id: str | None = Field(
        default=None, description="Existing file ID to update (optional)"
    )

    @field_validator("target_connection_id", "session_id", "existing_data_id")
    @classmethod
    def validate_uuid_format(cls, v: str | None) -> str | None:
        """Validate that UUID fields contain valid UUID strings."""
        if v is None or v == "":
            return v
        try:
            UUID(v)
            return v
        except ValueError as e:
            raise ValueError(f"Invalid UUID format: {v}") from e


@job(
    job_type="python.jobs.ExecuteQueryJob",
    name="Execute Query",
    description="Executes a SQL query in a query session",
    category=JobCategory.DATAPROCESSING,
    params_model=ExecuteQueryParams,
    required_permissions=[
        JobPermissions.EXECUTE,
        QuerySessionPermissions.EXECUTE,
    ],
    display_parameter="sql",
    is_system_job=True,
    icon="database",
)
class ExecuteQueryJob(BasePythonJob[ExecuteQueryParams]):
    """
    Job for executing SQL queries in query sessions.

    This job:
    1. Resolves the target engine (federated DuckDB session or native pushdown)
    2. Executes the provided SQL query
    3. Returns formatted results with proper error handling
    """

    async def execute_job(self, context: JobContext, parameters: ExecuteQueryParams) -> JobResult:
        """Execute the query in a query session or against a native data source."""
        try:
            project_id = context.project_id
            if not project_id:
                return JobResult.error_result("Project ID not available in job context")

            sql = parameters.sql
            session_id = parameters.session_id
            query_timeout_seconds = parameters.query_timeout_seconds
            target_connection_id = parameters.target_connection_id or None

            engine_type = QueryEngineType.DUCKDB
            if target_connection_id:
                connections = await context.get_catalog_service().list_connections()
                connection = next(
                    (item for item in connections if str(item.id) == str(target_connection_id)),
                    None,
                )
                if connection is None:
                    return JobResult.error_result(
                        f"Data source {target_connection_id} was not found."
                    )
                if not connection.enabled or not connection.is_query_ready:
                    reason = (
                        "disabled"
                        if not connection.enabled
                        else connection.readiness_reason or "not ready"
                    )
                    return JobResult.error_result(
                        f"Data source '{connection.display_name}' is unavailable: {reason}."
                    )
                engine_type = resolve_query_engine_type_for_connection(connection)
                if engine_type == QueryEngineType.DUCKDB:
                    # Federated connections are already attached to the DuckDB
                    # session; only native pushdown targets route elsewhere.
                    target_connection_id = None

            chat_session_id = await _resolve_chat_session_id(context)
            effective_session_id: str | None = None
            working_tables = ()
            if target_connection_id is None:
                effective_session_id = (
                    await context.get_query_session_service().get_or_create_session(
                        project_id=project_id,
                        session_id=session_id,
                        session_name="Agent Session",
                    )
                )
                runtime_provider = context.get_runtime_provider()
                working_tables = await load_chat_working_tables(
                    project_id=str(project_id),
                    chat_session_id=chat_session_id,
                    chat_session_service=runtime_provider.get_chat_session_service(),
                    file_service=context.get_file_service(),
                    working_table_ids=parameters.working_table_ids,
                )

            await context.log_debug(
                f"Executing query for project {project_id} on {engine_type.value}"
                + (f" target {target_connection_id}" if target_connection_id else "")
            )

            engine = None
            try:
                runtime_provider = context.get_runtime_provider()
                lock_key = (
                    effective_session_id
                    if effective_session_id
                    else f"__ephemeral__{project_id}__{target_connection_id or 'federated'}"
                )
                async with session_execution_lock(lock_key):
                    engine = await resolve_engine_for_session(
                        engine_type=engine_type,
                        runtime_provider=runtime_provider,
                        request=QueryEngineRequest(
                            project_id=str(project_id),
                            session_id=effective_session_id,
                            target_connection_id=target_connection_id,
                            working_tables=working_tables,
                        ),
                    )
                    await engine.connect()

                    sql_preview = sql[:100] + "..." if len(sql) > 100 else sql
                    await context.log_debug(f"Executing query on {engine_type}: {sql_preview}")

                    start_time = time.time()

                    try:
                        table = await asyncio.wait_for(
                            engine.fetch_data_table(sql, max_rows=QueryConstants.MAX_FETCH_ROWS),
                            timeout=query_timeout_seconds,
                        )
                        last_result = table
                    except TimeoutError:
                        error_msg = (
                            f"Query execution timed out after {query_timeout_seconds} seconds"
                        )
                        await context.log_error(error_msg)
                        return JobResult.error_result(error_msg)
                    except Exception as query_error:
                        error_msg = f"Query execution failed: {query_error!s}"
                        await context.log_error(error_msg)
                        return JobResult.error_result(error_msg)

                    total_execution_time_ms = int((time.time() - start_time) * 1000)
                    identity_key = (
                        build_data_identity_key(
                            sql,
                            target_connection_id=target_connection_id,
                            engine_type=engine_type,
                        )
                        if last_result and (last_result.row_count or 0) > 0
                        else None
                    )
                    final_result_data = QueryResponse(
                        result=last_result,
                        total_execution_time_ms=total_execution_time_ms,
                        success=True,
                        error_message=None,
                        data_id=None,
                        sql=parameters.sql,
                        provenance=ArtifactProvenance(
                            origin=ArtifactOrigin.SQLQUERY,
                            chat_session_id=chat_session_id,
                            identity_key=identity_key,
                        ),
                    )

                    store_result_name = parameters.store_result_name
                    existing_data_id = parameters.existing_data_id

                    total_rows = (last_result.row_count or 0) if last_result else 0
                    persist_result = bool(last_result) and should_persist_result(
                        row_count=total_rows,
                        store_as_resource=parameters.store_result_as_resource,
                        threshold_rows=parameters.store_result_threshold_rows,
                    )

                    if persist_result and last_result:
                        file_service = context.get_file_service()
                        file_id = await file_service.store_query_results_as_file(
                            project_id=project_id,
                            query_response=final_result_data,
                            session_id=effective_session_id,
                            existing_file_id=existing_data_id,
                            name=store_result_name,
                            chat_session_id=chat_session_id,
                        )
                        if file_id:
                            final_result_data.data_id = file_id
                            if final_result_data.result:
                                res = final_result_data.result
                                if res.rows:
                                    res.rows = res.rows[: QueryConstants.PREVIEW_ROW_LIMIT]

                            await context.log_info(
                                f"Query results stored as file: {file_id}. "
                                f"Preview rows retained "
                                f"(max {QueryConstants.PREVIEW_ROW_LIMIT})."
                            )

                    if effective_session_id:
                        await context.get_query_session_service().update_query_session(
                            session_id=effective_session_id,
                            project_id=project_id,
                            status=QuerySessionStatus.ACTIVE,
                        )

                    return JobResult.success_result(
                        message="Query executed successfully",
                        data=final_result_data.model_dump(by_alias=True),
                    )
            except Exception as session_error:
                await context.log_error(f"Failed to execute query: {session_error}")
                return JobResult.error_result(f"Session error: {session_error!s}")
            finally:
                if engine and hasattr(engine, "dispose"):
                    await engine.dispose()
        except Exception as e:
            await context.log_error(f"Unexpected error in ExecuteQueryJob: {e}")
            return JobResult.error_result(f"Job execution failed: {e}")


async def _resolve_chat_session_id(context: JobContext) -> str | None:
    """Resolve the chat session that owns this query run, if any.

    The chat session is recorded on the durable execution-run context when the
    run is queued, so the worker can recover provenance without it being a
    serialized job parameter (which crosses the queue/process boundary).
    Provenance is read through the provider port so the same job body runs
    against any runtime composition.
    """
    try:
        provenance_service = context.get_execution_run_context_service()
        provenance = await provenance_service.get_run_provenance(context.job_run_id)
        if provenance and provenance.chat_session_id:
            return provenance.chat_session_id
    except Exception as exc:  # pragma: no cover - best-effort provenance
        logger.warning("Failed to resolve chat session for run %s: %s", context.job_run_id, exc)
    return None
