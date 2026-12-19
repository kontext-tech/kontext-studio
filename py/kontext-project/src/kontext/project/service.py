"""Project-domain service implementation."""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from kontext.common.config import get_config
from kontext.common.project_scoped import ProjectScopedService
from kontext.data import get_sync_db_session
from kontext.data.models import Project
from kontext.data.project_configuration import normalize_project_configuration
from kontext.schema import ProjectConfiguration, ProjectModel

from .local import (
    resolve_local_project_configuration,
    to_project_model,
    write_local_project_configuration,
)

logger = logging.getLogger(__name__)


class ProjectService(ProjectScopedService):
    """Business service for project-level operations."""

    def __init__(self, project_id: UUID):
        super().__init__(project_id)

    async def sync_project_async(self, model: ProjectModel) -> None:
        def _sync() -> None:
            configuration = normalize_project_configuration(model.configuration)
            is_local = get_config().local_mode
            if is_local and configuration is not None:
                write_local_project_configuration(str(self.project_id), configuration)
            stored_configuration = (
                None
                if is_local
                else (
                    configuration.model_dump(by_alias=True) if configuration is not None else None
                )
            )

            with get_sync_db_session() as session:
                project = session.get(Project, self.project_uuid)
                created_at = model.date_created
                modified_at = model.date_modified
                deleted_at = model.date_deleted

                owner_uuid = None
                if model.owner_id:
                    try:
                        owner_uuid = UUID(model.owner_id)
                    except Exception:
                        logger.warning("Invalid owner_id format: %s", model.owner_id)

                modified_by_uuid = None
                if model.modified_by_user_id:
                    try:
                        modified_by_uuid = UUID(model.modified_by_user_id)
                    except Exception:
                        logger.warning(
                            "Invalid modified_by_user_id format: %s",
                            model.modified_by_user_id,
                        )

                if project:
                    project.project_name = model.project_name
                    project.project_code = model.project_code
                    project.configuration = stored_configuration
                    project.project_description = model.project_description
                    project.owner_id = owner_uuid
                    project.access_level = model.access_level.value if model.access_level else None
                    project.date_created = created_at
                    project.modified_by_user_id = modified_by_uuid
                    project.date_modified = modified_at
                    project.is_deleted = model.is_deleted or False
                    project.date_deleted = deleted_at
                    logger.info("Updated project %s", self.project_id)
                else:
                    project = Project(
                        id=self.project_id,
                        project_name=model.project_name,
                        project_code=model.project_code,
                        configuration=stored_configuration,
                        project_description=model.project_description,
                        owner_id=owner_uuid,
                        access_level=model.access_level.value if model.access_level else None,
                        date_created=created_at,
                        modified_by_user_id=modified_by_uuid,
                        date_modified=modified_at,
                        is_deleted=model.is_deleted or False,
                        date_deleted=deleted_at,
                    )
                    session.add(project)
                    logger.info("Created new project record for %s", self.project_id)

                session.commit()

        try:
            await asyncio.to_thread(_sync)
        except Exception as exc:
            logger.error("Failed to sync project %s: %s", self.project_id, exc)
            raise

    async def get_project_configuration_async(self) -> ProjectConfiguration | None:
        def _get() -> ProjectConfiguration | None:
            with get_sync_db_session() as session:
                project = session.get(Project, self.project_uuid)
                if not project:
                    return None
                resolved = resolve_local_project_configuration(
                    str(self.project_id), project.configuration
                )
                return normalize_project_configuration(resolved)

        try:
            return await asyncio.to_thread(_get)
        except Exception as exc:
            logger.error(
                "Failed to get configuration for project %s: %s",
                self.project_id,
                exc,
            )
            return None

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
