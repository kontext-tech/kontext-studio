"""Execution-owned job metadata helpers."""

from __future__ import annotations

import re

from kontext.common import NotFoundError
from kontext.jobs.job_registry import get_job_registry
from kontext.schema import (
    JobCategory,
    JobExecutionRuntime,
    UnifiedJobParameterModel,
    UnifiedJobTypeModel,
)

_AGENT_CHAT_JOB_TYPE = "python.agent.ChatSessionRun"
_AGENT_CHAT_JOB_NAME = "Agent Chat Session Run"
_WORKFLOW_ROOT_JOB_TYPE_PATTERN = re.compile(
    r"^python\.workflow\.(?P<workflow_key>[A-Za-z0-9_]+)\.Root$"
)


def _get_synthetic_job_type(job_type: str) -> UnifiedJobTypeModel | None:
    if job_type == _AGENT_CHAT_JOB_TYPE:
        return UnifiedJobTypeModel(
            type=_AGENT_CHAT_JOB_TYPE,
            name=_AGENT_CHAT_JOB_NAME,
            description="Interactive chat-linked agent execution run.",
            category=JobCategory.PROCESSING,
            runtime=JobExecutionRuntime("Python"),
            parameters=[],
            is_system_job=True,
            required_permissions=[],
        )

    workflow_match = _WORKFLOW_ROOT_JOB_TYPE_PATTERN.match(job_type)
    if workflow_match is None:
        return None

    workflow_key = workflow_match.group("workflow_key")
    workflow_label = workflow_key.replace("_", " ").strip()
    return UnifiedJobTypeModel(
        type=job_type,
        name=f"{workflow_label.title()} Workflow Root",
        description=(f"System-managed workflow root for '{workflow_label or workflow_key}'."),
        category=JobCategory.PROCESSING,
        runtime=JobExecutionRuntime("Python"),
        parameters=[],
        is_system_job=True,
        required_permissions=[],
    )


def list_job_types_service() -> list[UnifiedJobTypeModel]:
    registry = get_job_registry()
    job_registrations = registry.get_all_jobs()

    return [
        UnifiedJobTypeModel(
            type=registration.type,
            name=registration.name,
            description=registration.description,
            category=registration.category,
            runtime=JobExecutionRuntime("Python"),
            parameters=[
                UnifiedJobParameterModel(
                    name=p.name,
                    type=p.type,
                    required=p.required,
                    default_value=p.default_value,
                    description=p.description,
                )
                for p in (registration.parameters or [])
            ],
            is_system_job=False,
            required_permissions=[],
        )
        for registration in job_registrations
    ]


def get_job_type_service(job_type: str) -> UnifiedJobTypeModel:
    synthetic = _get_synthetic_job_type(job_type)
    if synthetic is not None:
        return synthetic

    registry = get_job_registry()
    metadata = registry.get_job_metadata(job_type)

    if not metadata:
        raise NotFoundError(f"Job type {job_type} not found")

    return UnifiedJobTypeModel(
        type=job_type,
        name=metadata.name,
        description=metadata.description,
        category=metadata.category,
        runtime=JobExecutionRuntime("Python"),
        parameters=[
            UnifiedJobParameterModel(
                name=p.name,
                type=p.type,
                required=p.required,
                default_value=p.default_value,
                description=p.description,
            )
            for p in (metadata.parameters or [])
        ],
        is_system_job=False,
        required_permissions=[],
    )
