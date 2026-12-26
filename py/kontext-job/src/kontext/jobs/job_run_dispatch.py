"""Internal helpers for creating queued job runs.

Local mode persists every run as ``Queued`` and lets the embedded worker claim
it from the database; there is no external broker in the shipped profile.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable
from typing import Any
from uuid import UUID

from kontext.common.jobs.trigger_actor import format_trigger_actor
from kontext.data import JobRunDataService
from kontext.schema import (
    CreateJobRequest,
    JobRetryStrategy,
    JobRunModel,
    JobTriggerType,
    TriggerActorModel,
)

logger = logging.getLogger(__name__)


def _normalize_parameters(
    parameters: str | dict[str, Any] | None,
) -> tuple[str | None, dict[str, Any]]:
    """Return parameters as both JSON text and a dict."""
    if parameters is None:
        return None, {}

    if isinstance(parameters, str):
        try:
            parsed = json.loads(parameters)
        except json.JSONDecodeError:
            return parameters, {}
        return parameters, parsed if isinstance(parsed, dict) else {}

    return json.dumps(parameters), parameters


async def create_queued_job_run(
    *,
    project_id: UUID | str,
    job_id: UUID | str,
    parameters: str | dict[str, Any] | None,
    triggered_by: TriggerActorModel | None,
    trigger_id: UUID | str | None = None,
    trigger_type: JobTriggerType = JobTriggerType.MANUAL,
    trigger_configuration: str | None = None,
    attempt_count: int = 0,
    execution_id: str | None = None,
) -> JobRunModel:
    """Persist a queued job run for the embedded worker to claim."""
    run_service = JobRunDataService(project_id=project_id)
    parameters_json, _ = _normalize_parameters(parameters)
    job_run = await run_service.create_run_async(
        job_id=job_id,
        parameters=parameters_json,
        trigger_id=trigger_id,
        status="Queued",
        triggered_by=triggered_by,
        trigger_type=trigger_type,
        trigger_configuration=trigger_configuration,
        attempt_count=attempt_count,
        execution_id=execution_id,
    )
    if not job_run.id:
        raise ValueError(f"Created queued job run for job {job_id} has no ID")
    logger.info("Created queued job run %s for job %s", job_run.id, job_id)
    return job_run


async def create_job_run(
    *,
    project_id: UUID | str,
    owner_id: UUID | str | None,
    job_class: Any,
    job_params: Any,
    triggered_by: TriggerActorModel | None,
    trigger_type: JobTriggerType = JobTriggerType.MANUAL,
    timeout_minutes: int,
    created_by: str | None = None,
    on_run_created: Any = None,
) -> JobRunModel:
    """Create the job (if needed) and a queued run for the embedded worker.

    Resolves the job row for the owner, creates a queued run with JSON
    parameters, lets the caller link the run to domain state (via
    ``on_run_created``) while it is still queued, and returns the run.

    ``job_class`` must expose ``get_job_metadata()``; ``job_params`` is a
    Pydantic model or plain dict serialized with camelCase aliases.
    """
    from kontext.data import JobDataService

    metadata = job_class.get_job_metadata()
    label = created_by or (format_trigger_actor(triggered_by) if triggered_by else "System")
    job_service = JobDataService(project_id)
    job = await job_service.get_or_create_job_for_owner_async(
        job_type=metadata.type,
        owner_id=owner_id,
        request=CreateJobRequest(
            name=metadata.name,
            type=metadata.type,
            description=metadata.description,
            timeout=timeout_minutes * 60,
            is_enabled=True,
            retry_strategy=JobRetryStrategy.NONE,
            retry_limit=0,
        ),
        created_by=label,
    )

    parameters = (
        job_params.model_dump(mode="json", by_alias=True)
        if hasattr(job_params, "model_dump")
        else job_params
    )
    parameters_json, _ = _normalize_parameters(parameters)
    run_service = JobRunDataService(project_id)
    job_run = await run_service.create_run_async(
        job_id=UUID(str(job.id)),
        parameters=parameters_json,
        status="Queued",
        triggered_by=triggered_by,
        trigger_type=trigger_type,
    )
    if not job_run.id:
        raise ValueError(f"Created queued job run for {metadata.type} has no ID")

    if on_run_created is not None:
        result = on_run_created(job_run)
        if isinstance(result, Awaitable):
            await result

    logger.info("Created queued job run %s for %s", job_run.id, metadata.type)
    return job_run


async def handle_run_status_change_hook(project_id: UUID | str, run_id: UUID | str) -> None:
    """Composition hook for run-status side effects (workflow orchestration).

    Engine adapters and worker transports receive this callable instead of
    importing the execution orchestration layer directly.
    """
    from kontext.jobs.workflows import WorkflowOrchestrationService

    await WorkflowOrchestrationService().handle_run_status_change_async(
        project_id=UUID(str(project_id)),
        run_id=UUID(str(run_id)),
    )
