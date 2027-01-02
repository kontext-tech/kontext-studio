"""Query execution orchestration."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Sequence
from uuid import UUID

from kontext.common.jobs.trigger_actor import format_trigger_actor, user_actor
from kontext.data import (
    ExecutionRunContextDataService,
    QueryHistoryDataService,
    QuerySessionDataService,
)
from kontext.jobs.job_run_dispatch import create_job_run
from kontext.jobs.lifecycle import ExecutionLifecycleService
from kontext.jobs.polling import poll_job_run_completion
from kontext.query.jobs.execute_query_job import ExecuteQueryJob, ExecuteQueryParams
from kontext.schema import (
    ArtifactOrigin,
    ArtifactProvenance,
    CreateQueryRequest,
    JobTriggerType,
    QueryExecRequest,
    QueryResponse,
    QuerySessionStatus,
    TriggerActorModel,
    TriggerActorType,
)

from .context import QueryAccessContext
from .errors import QueryServiceError

logger = logging.getLogger(__name__)
_EXECUTION_LIFECYCLE = ExecutionLifecycleService()


async def execute_query_sync(
    *,
    request: QueryExecRequest,
    access_context: QueryAccessContext,
    working_table_ids: Sequence[str] | None = None,
) -> QueryResponse:
    session = _get_authorized_active_session(request=request, access_context=access_context)
    project_id = UUID(str(session.project_id))

    query_timeout = int(request.query_timeout_seconds or 300)
    job_run = await _create_query_execution_run(
        request=request,
        project_id=project_id,
        user_id=access_context.user_id,
        actor_label=access_context.actor_label,
        working_table_ids=working_table_ids,
    )
    job_run_id = UUID(str(job_run.id))
    return await _await_query_job_response(
        project_id=project_id,
        job_run_id=job_run_id,
        sql_query=request.sql_query,
        session_id=str(request.session_id),
        query_timeout=query_timeout,
        access_context=access_context,
    )


async def execute_targeted_query_sync(
    *,
    project_id: UUID | str,
    sql_query: str,
    target_connection_id: UUID | str,
    access_context: QueryAccessContext,
    query_timeout_seconds: int | None = None,
    triggered_by: TriggerActorModel | None = None,
    chat_session_id: str | None = None,
    parent_run_id: str | None = None,
    store_result_as_resource: bool = False,
    store_result_threshold_rows: int | None = None,
    store_result_name: str | None = None,
    working_table_ids: Sequence[str] | None = None,
) -> QueryResponse:
    """Run a SQL statement against a targeted data source via the job queue."""
    project_uuid = UUID(str(project_id))
    query_timeout = int(query_timeout_seconds or 300)
    params = ExecuteQueryParams(
        sql=sql_query,
        session_id=None,
        target_connection_id=str(target_connection_id),
        query_timeout_seconds=query_timeout,
        working_table_ids=list(working_table_ids) if working_table_ids else None,
        store_result_as_resource=store_result_as_resource or False,
        store_result_threshold_rows=store_result_threshold_rows,
        store_result_name=store_result_name,
    )
    triggered_by_actor = triggered_by or user_actor(str(access_context.user_id))
    triggered_by_label = access_context.actor_label or format_trigger_actor(triggered_by_actor)

    job_run = await create_job_run(
        project_id=project_uuid,
        owner_id=access_context.user_id,
        job_class=ExecuteQueryJob,
        job_params=params,
        triggered_by=triggered_by_actor,
        trigger_type=JobTriggerType.INTERACTIVE,
        created_by=triggered_by_label,
        timeout_minutes=int(max(1, (query_timeout + 60) // 60)),
        on_run_created=lambda run: _upsert_query_execution_context(
            project_id=project_uuid,
            job_run_id=UUID(str(run.id)),
            chat_session_id=chat_session_id,
            parent_run_id=parent_run_id,
        ),
    )
    return await _await_query_job_response(
        project_id=project_uuid,
        job_run_id=UUID(str(job_run.id)),
        sql_query=sql_query,
        session_id=None,
        query_timeout=query_timeout,
        access_context=access_context,
    )


async def _await_query_job_response(
    *,
    project_id: UUID,
    job_run_id: UUID,
    sql_query: str,
    session_id: str | None,
    query_timeout: int,
    access_context: QueryAccessContext,
) -> QueryResponse:
    start_time = time.time()
    poll_result = await poll_job_run_completion(
        project_id=project_id,
        job_run_id=str(job_run_id),
        timeout_seconds=float(query_timeout + 30),
    )
    if poll_result is None:
        raise QueryServiceError(504, f"Query execution timed out after {query_timeout + 30}s")

    execution_duration_ms = int((time.time() - start_time) * 1000)
    user_id = str(access_context.user_id)

    if poll_result.succeeded and poll_result.result_data:
        try:
            execution_data = json.loads(poll_result.result_data)
        except json.JSONDecodeError:
            return QueryResponse(
                success=False,
                error_message="Failed to parse query results",
                data_id=None,
            )

        query_data = (
            execution_data["data"]
            if isinstance(execution_data.get("data"), dict)
            else execution_data
        )
        query_response = QueryResponse(**query_data)
        total_row_count = query_response.result.row_count if query_response.result else 0
        if query_response.success:
            # The queued job's stored payload has no actor context; stamp the
            # authoritative provenance here from the authorized requester.
            query_response.provenance = ArtifactProvenance(
                origin=ArtifactOrigin.SQLQUERY,
                created_by=TriggerActorModel(
                    type=TriggerActorType.USER, id=str(access_context.user_id)
                ),
                execution_run_id=str(job_run_id),
            )

        await _record_query_execution(
            project_id=str(access_context.project_id),
            user_id=user_id,
            create_query_request=CreateQueryRequest(
                code=sql_query,
                succeeded=query_response.success or False,
                record_count=total_row_count if query_response.success else None,
                message=query_response.error_message,
                session_id=session_id,
                job_run_id=str(job_run_id),
                duration_ms=execution_duration_ms,
            ),
        )
        return query_response

    await _record_query_execution(
        project_id=str(access_context.project_id),
        user_id=user_id,
        create_query_request=CreateQueryRequest(
            code=sql_query,
            succeeded=False,
            record_count=None,
            message=(poll_result.error_message or f"Query execution {poll_result.status}"),
            session_id=session_id,
            job_run_id=str(job_run_id),
            duration_ms=execution_duration_ms,
        ),
    )
    return QueryResponse(
        success=False,
        error_message=(poll_result.error_message or f"Query execution {poll_result.status}"),
        data_id=None,
        # Failed runs persist too; stamp the run so clients can link back to
        # it exactly like successful responses do.
        provenance=ArtifactProvenance(
            origin=ArtifactOrigin.SQLQUERY,
            created_by=TriggerActorModel(
                type=TriggerActorType.USER, id=str(access_context.user_id)
            ),
            execution_run_id=str(job_run_id),
        ),
    )


def _get_authorized_active_session(
    *,
    request: QueryExecRequest,
    access_context: QueryAccessContext,
):
    query_session_data_service = QuerySessionDataService(str(access_context.project_id))
    session = query_session_data_service.get_session(
        str(request.session_id),
        owner_id=(
            str(access_context.effective_owner_id) if access_context.effective_owner_id else None
        ),
    )
    if not session:
        raise QueryServiceError(404, f"Session {request.session_id} not found")

    if str(session.project_id) != str(access_context.project_id):
        raise QueryServiceError(403, "Session does not belong to the authorized project")

    if not access_context.project_scope and str(session.owner_id) != str(access_context.user_id):
        raise QueryServiceError(403, "Session belongs to another user. Access denied.")

    if session.status != QuerySessionStatus.ACTIVE:
        raise QueryServiceError(
            400,
            f"Session is not active (status: {session.status}). "
            "Please ensure the session is properly initialized.",
        )

    return session


async def _create_query_execution_run(
    *,
    request: QueryExecRequest,
    project_id: UUID,
    user_id: UUID,
    actor_label: str | None = None,
    working_table_ids: Sequence[str] | None = None,
):
    query_timeout = int(request.query_timeout_seconds or 300)
    params = ExecuteQueryParams(
        sql=request.sql_query,
        session_id=str(request.session_id),
        query_timeout_seconds=query_timeout,
        working_table_ids=list(working_table_ids) if working_table_ids else None,
        store_result_as_resource=request.store_result_as_resource or False,
        store_result_threshold_rows=request.store_result_threshold_rows,
        store_result_name=request.store_result_name,
        existing_data_id=(str(request.existing_data_id) if request.existing_data_id else None),
    )

    triggered_by_actor = request.triggered_by or user_actor(str(user_id))
    triggered_by_label = actor_label or format_trigger_actor(triggered_by_actor)

    job_run = await create_job_run(
        project_id=project_id,
        owner_id=user_id,
        job_class=ExecuteQueryJob,
        job_params=params,
        triggered_by=triggered_by_actor,
        trigger_type=JobTriggerType.INTERACTIVE,
        created_by=triggered_by_label,
        timeout_minutes=int(max(1, (query_timeout + 60) // 60)),
        on_run_created=lambda run: _upsert_query_execution_context(
            project_id=project_id,
            job_run_id=UUID(str(run.id)),
            chat_session_id=request.chat_session_id,
            parent_run_id=request.parent_run_id,
        ),
    )
    return job_run


async def _upsert_query_execution_context(
    *,
    project_id: UUID,
    job_run_id: UUID,
    chat_session_id: str | None,
    parent_run_id: str | None,
) -> None:
    if not chat_session_id and not parent_run_id:
        return

    context_service = ExecutionRunContextDataService(project_id)
    root_run_id: UUID | None = None

    if parent_run_id:
        parent_context = await context_service.get_by_run_id_async(parent_run_id)
        if parent_context and parent_context.root_run_id is not None:
            root_run_id = parent_context.root_run_id
        else:
            root_run_id = UUID(str(parent_run_id))

    await context_service.upsert_context_async(
        run_id=job_run_id,
        chat_session_id=chat_session_id,
        parent_run_id=parent_run_id,
        root_run_id=root_run_id,
    )


async def _record_query_execution(
    *,
    project_id: str,
    user_id: str,
    create_query_request: CreateQueryRequest,
) -> None:
    try:
        query_data_service = QueryHistoryDataService(project_id)
        await asyncio.to_thread(query_data_service.record_query, create_query_request, user_id)
    except Exception as record_error:
        logger.warning("Failed to record query execution history: %s", record_error)
