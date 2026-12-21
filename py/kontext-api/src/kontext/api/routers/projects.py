"""
Project management API endpoints.

Provides project CRUD operations backed by SQLite. The read-only host project
list and lookup boundary lives under /host/projects*.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from kontext.account import UserProfile
from kontext.project import (
    create_project_service,
    delete_project_service,
    get_project_service,
    update_project_service,
)
from kontext.schema import (
    CreateProjectRequest,
    ProjectModel,
    UpdateProjectRequest,
)

from ..dependencies import PROJECT_ID_PATH
from ..dependencies.local_auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/project", tags=["Projects"])


@router.get("/foundation-models")
def get_foundation_models() -> list[dict[str, Any]]:
    """Return available LLM foundation models."""
    from kontext.llm import LanguageModelService

    svc = LanguageModelService()
    models = svc.list_model_definitions()
    return [m.model_dump(by_alias=True) for m in models]


@router.post("")
def create_project(
    request: CreateProjectRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
) -> ProjectModel:
    """Create a new local project."""
    result = create_project_service(request, current_user)
    logger.info("Created local project '%s' (%s)", request.project_name, result.id)
    return result


@router.get("/{projectId}")
def get_project(project_id: Annotated[str, PROJECT_ID_PATH]) -> ProjectModel:
    """Get a project by ID."""
    return get_project_service(project_id)


@router.put("/{projectId}")
def update_project(
    project_id: Annotated[str, PROJECT_ID_PATH],
    request: UpdateProjectRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
) -> ProjectModel:
    """Update project metadata."""
    return update_project_service(project_id, request, current_user)


@router.delete("/{projectId}")
def delete_project(
    project_id: Annotated[str, PROJECT_ID_PATH],
    current_user: Annotated[UserProfile, Depends(get_current_user)],
) -> dict[str, str]:
    """Soft-delete a project."""
    _ = current_user
    return delete_project_service(project_id)
