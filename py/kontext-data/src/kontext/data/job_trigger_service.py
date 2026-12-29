"""Job trigger data service for CRUD operations on job triggers.

Returns view models from kontext-schema. Uses sync SQLAlchemy sessions with
asyncio.to_thread() for async compatibility.
"""

import asyncio
import logging
from uuid import UUID

from sqlalchemy import select

from kontext.schema import JobTriggerModel, JobTriggerType, TriggerActorModel

from .base_service import ProjectDataService
from .converters import JobTriggerConverter
from .models import JobTrigger

logger = logging.getLogger(__name__)


def _trigger_actor_type(actor: TriggerActorModel | None) -> str | None:
    return actor.type.value if actor else None


def _trigger_actor_id(actor: TriggerActorModel | None) -> str | None:
    return actor.id if actor else None


class JobTriggerDataService(ProjectDataService):
    """Service for managing JobTrigger entities in project databases.

    Uses sync SQLAlchemy sessions with asyncio.to_thread() wrappers
    for async compatibility.
    Returns view models from kontext-schema for API compatibility.
    """

    async def create_trigger_async(
        self,
        *,
        job_id: UUID,
        trigger_type: JobTriggerType,
        configuration: str,
        triggered_by: TriggerActorModel | None = None,
    ) -> JobTriggerModel:
        """Create a new job trigger (async wrapper)."""
        return await asyncio.to_thread(
            self._create_trigger_sync,
            job_id=job_id,
            trigger_type=trigger_type,
            configuration=configuration,
            triggered_by=triggered_by,
        )

    def _create_trigger_sync(
        self,
        *,
        job_id: UUID,
        trigger_type: JobTriggerType,
        configuration: str,
        triggered_by: TriggerActorModel | None = None,
    ) -> JobTriggerModel:
        """Create a new job trigger.

        Args:
            job_id: The parent job ID.
            trigger_type: The trigger type (Scheduled, Event, Manual, etc.).
            configuration: JSON configuration for the trigger.
            triggered_by: Structured actor/artifact that created the trigger.

        Returns:
            The created JobTriggerModel.
        """
        with self._session_scope() as session:
            # Ensure parent job belongs to this project
            from .models import Job

            job_stmt = select(Job).where(Job.id == job_id, Job.project_id == self.project_uuid)
            logger.debug(
                "Looking up job by id=%s project_uuid=%s types: %s %s",
                job_id,
                self.project_uuid,
                type(job_id),
                type(self.project_uuid),
            )
            job = session.execute(job_stmt).scalar_one_or_none()
            if job is None:
                raise ValueError("Job not found for this project")

            trigger = JobTrigger(
                job_id=job_id,
                trigger_type=trigger_type.value,
                configuration=configuration,
                triggered_by_type=_trigger_actor_type(triggered_by),
                triggered_by_id=_trigger_actor_id(triggered_by),
            )
            session.add(trigger)
            session.flush()

            return JobTriggerConverter.to_view_model(
                trigger, project_id=self._project_id, project_name=self._project_name
            )

    def _get_or_create_trigger_sync(
        self,
        *,
        job_id: UUID,
        trigger_type: JobTriggerType,
        configuration: str = "{}",
        triggered_by: TriggerActorModel | None = None,
    ) -> JobTriggerModel:
        """Get or create a trigger by job, type, and actor.

        Args:
            job_id: The parent job ID.
            trigger_type: The trigger type.
            configuration: JSON configuration for the trigger.
            triggered_by: Structured actor/artifact that created the trigger.

        Returns:
            The created or existing JobTriggerModel.
        """
        with self._session_scope() as session:
            # Check if a trigger already exists for this job, type, and actor
            stmt = (
                select(JobTrigger)
                .where(
                    JobTrigger.job_id == job_id,
                    JobTrigger.trigger_type == trigger_type.value,
                    JobTrigger.triggered_by_type == _trigger_actor_type(triggered_by),
                    JobTrigger.triggered_by_id == _trigger_actor_id(triggered_by),
                    JobTrigger.is_deleted == False,  # noqa: E712
                )
                .order_by(JobTrigger.created_at, JobTrigger.id)
            )
            # Concurrent runs can create the same trigger twice; take the
            # earliest rather than raising on every later lookup.
            trigger = session.execute(stmt).scalars().first()

            if trigger is None:
                # Ensure parent job belongs to this project
                from .models import Job

                job_stmt = select(Job).where(Job.id == job_id, Job.project_id == self.project_uuid)
                job = session.execute(job_stmt).scalar_one_or_none()
                if job is None:
                    raise ValueError("Job not found for this project")

                trigger = JobTrigger(
                    job_id=job_id,
                    trigger_type=trigger_type.value,
                    configuration=configuration,
                    triggered_by_type=_trigger_actor_type(triggered_by),
                    triggered_by_id=_trigger_actor_id(triggered_by),
                )
                session.add(trigger)
                session.flush()

            return JobTriggerConverter.to_view_model(
                trigger, project_id=self._project_id, project_name=self._project_name
            )
