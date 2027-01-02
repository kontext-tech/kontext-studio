"""
Initialize Session Job

Initializes a DuckDB query session with the project's federated data sources.
"""

import logging

from pydantic import Field

from kontext.common.query.engine import QueryEngineRequest
from kontext.jobs.base import BaseJobParams, BasePythonJob
from kontext.jobs.decorators import job
from kontext.jobs.job_context import JobContext
from kontext.jobs.job_result import JobResult
from kontext.jobs.permissions import JobRequiredPermissions
from kontext.query.engine_factory import resolve_engine_for_session
from kontext.schema import JobCategory, QueryEngineType, QuerySessionStatus

logger = logging.getLogger(__name__)


class InitializeSessionParams(BaseJobParams):
    """Parameters for initializing query sessions."""

    session_id: str = Field(..., description="Session ID to initialize")
    project_id: str = Field(..., description="Project ID for the session")
    user_id: str | None = Field(default=None, description="User ID who owns the session")


@job(
    job_type="python.jobs.InitializeSessionJob",
    name="Initialize Session",
    description="Initializes a query session with the project's data sources",
    category=JobCategory.SYSTEMMAINTENANCE,
    params_model=InitializeSessionParams,
    required_permissions=JobRequiredPermissions.SYSTEM_INTERNAL,
    display_parameter="session_id",
    is_system_job=True,
    icon="power",
)
class InitializeSessionJob(BasePythonJob[InitializeSessionParams]):
    """Job for initializing query sessions."""

    async def execute_job(
        self, context: JobContext, parameters: InitializeSessionParams
    ) -> JobResult:
        """Execute session initialization."""
        session_id = parameters.session_id
        project_id = parameters.project_id
        user_id = parameters.user_id

        try:
            await context.log_info(
                f"Starting to initialize {QueryEngineType.DUCKDB} session "
                f"{session_id}, project {project_id}",
                {
                    "session_id": session_id,
                    "project_id": project_id,
                },
            )

            runtime_provider = context.get_runtime_provider()
            query_session_service = context.get_query_session_service()
            session_vm = await query_session_service.get_query_session(
                session_id=session_id, project_id=project_id
            )
            session_name = session_vm.session_name if session_vm else session_id

            engine = await resolve_engine_for_session(
                engine_type=QueryEngineType.DUCKDB,
                runtime_provider=runtime_provider,
                request=QueryEngineRequest(
                    project_id=str(project_id),
                    session_id=session_id,
                    user_id=user_id,
                ),
            )
            try:
                await engine.connect()
            finally:
                if hasattr(engine, "dispose"):
                    await engine.dispose()

            await self._update_session_status(
                context,
                session_id,
                project_id,
                QuerySessionStatus.ACTIVE,
            )

            await context.log_info(
                f"Session {session_id} initialized successfully: {session_name}",
                {
                    "session_name": session_name,
                    "session_status": QuerySessionStatus.ACTIVE,
                },
            )

            return JobResult.success_result(
                f"Session initialized successfully: {session_name}",
                data={
                    "session_name": session_name,
                    "session_id": session_id,
                },
            )
        except Exception as e:
            logger.error(f"Failed to initialize session {session_id}: {e}")

            await context.log_error(
                f"Session initialization failed: {e!s}",
                {
                    "error_message": str(e),
                    "session_id": session_id,
                    "project_id": project_id,
                },
            )

            try:
                await self._update_session_status(
                    context, session_id, project_id, QuerySessionStatus.ERROR
                )
            except Exception as status_error:
                logger.warning(f"Failed to update session status to Error: {status_error}")

            return JobResult.error_result(f"Session initialization failed: {e!s}")

    async def _update_session_status(
        self,
        context: JobContext,
        session_id: str,
        project_id: str,
        status: QuerySessionStatus,
    ) -> None:
        """Update session status via API."""
        query_session_service = context.get_query_session_service()
        await query_session_service.update_query_session(
            session_id=session_id,
            project_id=project_id,
            status=status,
        )
