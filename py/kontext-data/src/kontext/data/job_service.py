"""Job data service for internal job creation and lookup.

Returns view models from kontext-schema. Uses sync SQLAlchemy sessions with
asyncio.to_thread() wrappers.
"""

import asyncio
from uuid import UUID

from sqlalchemy import select

from kontext.schema import (
    CreateJobRequest,
    JobModel,
)

from .base_service import ProjectDataService, ensure_uuid, parse_uuid
from .converters import JobConverter
from .models import Job


class JobDataService(ProjectDataService):
    """Service for managing Job entities in project databases.

    Returns view models from kontext-schema for API compatibility.
    Uses sync SQLAlchemy operations with asyncio.to_thread() wrappers.
    """

    # =========================================================================
    # Async Interface (for FastAPI compatibility)
    # =========================================================================

    async def create_job_async(
        self,
        request: CreateJobRequest,
        *,
        owner_id: UUID | str | None = None,
        created_by: str | None = None,
    ) -> JobModel:
        """Create a new job (async wrapper)."""
        return await asyncio.to_thread(
            self._create_job_sync,
            request,
            owner_id=ensure_uuid(owner_id) if owner_id else None,
            created_by=created_by,
        )

    async def get_job_by_id_async(
        self, job_id: UUID | str, include_deleted: bool = False
    ) -> JobModel | None:
        """Get a job by ID (async wrapper)."""
        return await asyncio.to_thread(
            self._get_job_by_id_sync, ensure_uuid(job_id), include_deleted
        )

    async def get_job_by_type_async(
        self, job_type: str, include_deleted: bool = False
    ) -> JobModel | None:
        """Get a job by its type (async wrapper)."""
        return await asyncio.to_thread(self._get_job_by_type_sync, job_type, include_deleted)

    async def get_or_create_job_for_owner_async(
        self,
        job_type: str,
        owner_id: UUID | str | None,
        request: CreateJobRequest,
        *,
        created_by: str | None = None,
    ) -> JobModel:
        """Get or create a job by type and owner (async wrapper).

        Each user gets their own job instance for a given job type.
        This prevents different users from sharing the same job record.
        """
        return await asyncio.to_thread(
            self._get_or_create_job_for_owner_sync,
            job_type,
            ensure_uuid(owner_id) if owner_id else None,
            request,
            created_by=created_by,
        )

    async def _get_job_entity_async(
        self, job_id: UUID, include_deleted: bool = False
    ) -> Job | None:
        """Get the raw Job entity (for internal use) (async wrapper)."""
        return await asyncio.to_thread(self._get_job_entity_sync, job_id, include_deleted)

    # =========================================================================
    # Sync Implementation
    # =========================================================================

    def _create_job_sync(
        self,
        request: CreateJobRequest,
        *,
        owner_id: UUID | None = None,
        created_by: str | None = None,
    ) -> JobModel:
        """Create a new job."""
        with self._session_scope() as session:
            retry_strategy = request.retry_strategy.value if request.retry_strategy else "None"
            job = Job(
                name=request.name,
                type=request.type,
                description=request.description,
                schedule=request.schedule,
                parameters=request.parameters,
                project_id=parse_uuid(self._project_id),
                timeout=request.timeout or 3600,
                is_enabled=(request.is_enabled if request.is_enabled is not None else True),
                retry_strategy=retry_strategy,
                retry_limit=request.retry_limit or 3,
                owner_id=owner_id,
                created_by=created_by,
            )
            session.add(job)
            session.flush()

            return JobConverter.to_view_model(
                job, project_id=self._project_id, project_name=self._project_name
            )

    def _get_job_by_id_sync(self, job_id: UUID, include_deleted: bool = False) -> JobModel | None:
        """Get a job by ID."""
        with self._session_scope(commit=False) as session:
            stmt = select(Job).where(Job.id == job_id, Job.project_id == self.project_uuid)
            if not include_deleted:
                stmt = stmt.where(Job.is_deleted == False)  # noqa: E712
            result = session.execute(stmt)
            job = result.scalar_one_or_none()

            if job is None:
                return None

            return JobConverter.to_view_model(
                job, project_id=self._project_id, project_name=self._project_name
            )

    def _get_job_by_type_sync(
        self, job_type: str, include_deleted: bool = False
    ) -> JobModel | None:
        """Get a job by its type."""
        with self._session_scope(commit=False) as session:
            stmt = select(Job).where(
                Job.type == job_type, Job.project_id == parse_uuid(self._project_id)
            )
            if not include_deleted:
                stmt = stmt.where(Job.is_deleted == False)  # noqa: E712
            result = session.execute(stmt)
            job = result.scalar_one_or_none()

            if job is None:
                return None

            return JobConverter.to_view_model(
                job, project_id=self._project_id, project_name=self._project_name
            )

    def _get_or_create_job_for_owner_sync(
        self,
        job_type: str,
        owner_id: UUID | None,
        request: CreateJobRequest,
        *,
        created_by: str | None = None,
    ) -> JobModel:
        """Get or create a job by type and owner."""
        with self._session_scope() as session:
            stmt = select(Job).where(
                Job.type == job_type,
                Job.project_id == self.project_uuid,
                Job.is_deleted == False,  # noqa: E712
            )
            if owner_id is not None:
                stmt = stmt.where(Job.owner_id == owner_id)
            else:
                stmt = stmt.where(Job.owner_id.is_(None))

            result = session.execute(stmt)
            job = result.scalar_one_or_none()

            if job is not None:
                return JobConverter.to_view_model(
                    job, project_id=self._project_id, project_name=self._project_name
                )

            retry_strategy = str(request.retry_strategy) if request.retry_strategy else "None"
            job = Job(
                name=request.name,
                type=request.type,
                description=request.description,
                schedule=request.schedule,
                parameters=request.parameters,
                project_id=parse_uuid(self._project_id),
                timeout=request.timeout or 3600,
                is_enabled=(request.is_enabled if request.is_enabled is not None else True),
                retry_strategy=retry_strategy,
                retry_limit=request.retry_limit or 3,
                owner_id=owner_id,
                created_by=created_by,
            )
            session.add(job)
            session.flush()

            return JobConverter.to_view_model(
                job, project_id=self._project_id, project_name=self._project_name
            )

    # =========================================================================
    # Internal Methods (for use by other services)
    # =========================================================================

    def _get_job_entity_sync(self, job_id: UUID, include_deleted: bool = False) -> Job | None:
        """Get the raw Job entity (for internal use by other services)."""
        with self._session_scope(commit=False) as session:
            stmt = select(Job).where(Job.id == job_id, Job.project_id == self.project_uuid)
            if not include_deleted:
                stmt = stmt.where(Job.is_deleted == False)  # noqa: E712
            result = session.execute(stmt)
            job = result.scalar_one_or_none()
            if job:
                return self._make_detached(session, job)
            return None
