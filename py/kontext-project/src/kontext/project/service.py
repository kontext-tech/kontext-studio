"""Project-domain service implementation."""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from kontext.common.project_scoped import ProjectScopedService
from kontext.data import get_sync_db_session
from kontext.data.models import Project
from kontext.schema import ProjectModel

from .local import (
    to_project_model,
)

logger = logging.getLogger(__name__)


class ProjectService(ProjectScopedService):
    """Business service for project-level operations."""

    def __init__(self, project_id: UUID):
        super().__init__(project_id)

    async def get_project_async(self, project_id: str | None = None) -> ProjectModel | None:
        self._validate_project_id(project_id)

        def _get_project() -> ProjectModel | None:
            with get_sync_db_session() as session:
                project = session.get(Project, self.project_uuid)
                if not project:
                    return None
                return to_project_model(project)

        try:
            return await asyncio.to_thread(_get_project)
        except Exception as exc:
            logger.error("Failed to get project %s: %s", self.project_id, exc)
            return None
