"""Project Job API endpoints for job type metadata.

Job definitions are created internally by the runtime; clients only inspect the
available job types and their parameter metadata.
"""

import logging
from typing import Annotated, Any

from fastapi import APIRouter

from kontext.auth import JobPermissions
from kontext.jobs.job_management import (
    get_job_type_service,
    list_job_types_service,
)
from kontext.schema import UnifiedJobTypeModel

from ..dependencies import (
    JOB_TYPE_PATH,
    PROJECT_ID_QUERY,
    AuthContext,
    create_auth_dependency,
)

logger = logging.getLogger(__name__)

router = APIRouter()


JOB_READ_AUTH = create_auth_dependency(required_permissions=[JobPermissions.READ])


@router.get(
    "/types",
    response_model=list[UnifiedJobTypeModel],
    operation_id="GetProjectJobTypes",
)
def get_job_types(
    project_id: PROJECT_ID_QUERY, auth_context: AuthContext[Any] = JOB_READ_AUTH
) -> list[UnifiedJobTypeModel]:
    """Get available job types from the Python job registry."""
    _ = project_id  # Used for authorization
    return list_job_types_service()


@router.get(
    "/types/{jobType:path}",
    response_model=UnifiedJobTypeModel,
    operation_id="GetProjectJobType",
)
def get_job_type(
    job_type: Annotated[str, JOB_TYPE_PATH],
    project_id: PROJECT_ID_QUERY,
    auth_context: AuthContext[Any] = JOB_READ_AUTH,
) -> UnifiedJobTypeModel:
    """Get details for a specific job type."""
    _ = project_id  # Used for authorization
    return get_job_type_service(job_type)
