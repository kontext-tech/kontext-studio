"""Shared session resolution logic for runtime query-session adapters.

Both the in-process adapter and the API-authorized adapter need the same
compatibility, reuse, catalog-revision, and session-lifecycle resolution. They
differ only in how sessions are looked up (owner scoping), how a new session is
initialized, and how SQL is executed; those differences remain in the
subclasses.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from kontext.common.catalog.catalog_aliases import composite_catalog_revision
from kontext.common.protocols import IQuerySessionServiceProtocol
from kontext.common.query.session_compatibility import (
    is_session_compatible,
    sort_sessions_by_preference,
)
from kontext.data import CatalogDataService, QuerySessionDataService
from kontext.schema import QuerySessionModel, QuerySessionStatus


class BaseQuerySessionService(IQuerySessionServiceProtocol):
    """Shared session resolution for runtime query-session services."""

    _project_id: str
    _data_service: QuerySessionDataService

    def _validate_project_id(self, project_id: UUID | str | None) -> None:
        if project_id is None:
            return
        if str(project_id) != self._project_id:
            raise ValueError(f"Project ID mismatch: {project_id} != {self._project_id}")

    @staticmethod
    def _optional_str(value: UUID | str | None) -> str | None:
        return str(value) if value else None

    def _reuse_owner_filter(self) -> str | None:
        """Owner filter applied when listing reusable sessions (None = any)."""
        return None

    async def _resolve_expected_catalog_revision(self) -> str | None:
        """Return the composite revision of the currently attached data sources."""
        connections = await CatalogDataService(self._project_id).list_connections_async()
        return composite_catalog_revision(connections)

    async def _list_compatible_sessions(
        self,
        *,
        expected_catalog_revision: str | None = None,
    ) -> list[QuerySessionModel]:
        sessions, _ = await asyncio.to_thread(
            self._data_service.list_sessions_by_status,
            self._reuse_owner_filter(),
            [QuerySessionStatus.ACTIVE, QuerySessionStatus.INITIALIZING],
            1,
            100,
            False,
        )
        compatible_sessions = [
            candidate
            for candidate in sessions
            if is_session_compatible(
                candidate,
                expected_catalog_revision=expected_catalog_revision,
            )
        ]
        return sort_sessions_by_preference(compatible_sessions)

    async def set_catalog_revision(self, session_id: UUID | str, revision: str | None) -> bool:
        """Record the catalog revision a session materialized."""
        return await self._data_service.set_catalog_revision_async(session_id, revision)

    async def get_most_recent_active_session(
        self, project_id: UUID | str
    ) -> QuerySessionModel | None:
        self._validate_project_id(project_id)
        expected_revision = await self._resolve_expected_catalog_revision()
        ordered_sessions = await self._list_compatible_sessions(
            expected_catalog_revision=expected_revision
        )
        return ordered_sessions[0] if ordered_sessions else None

    async def _ensure_created_session_ready(
        self,
        session_id: str,
        *,
        project_id: UUID | str,
    ) -> str:
        """Hook: make a newly created session usable (default: nothing to do)."""
        del project_id
        return session_id

    async def _ensure_session_active(
        self,
        session: QuerySessionModel,
        *,
        project_id: UUID | str,
    ) -> None:
        """Hook: bring a reused non-active session to ACTIVE (default: no-op)."""
        del session, project_id

    async def get_or_create_session(
        self,
        project_id: UUID | str,
        session_id: UUID | str | None = None,
        session_name: str | None = None,
    ) -> str:
        self._validate_project_id(project_id)
        session = None
        expected_revision = await self._resolve_expected_catalog_revision()

        if session_id:
            explicit_session = await self.get_query_session(session_id, project_id)
            if explicit_session and is_session_compatible(
                explicit_session,
                expected_session_id=session_id,
                expected_catalog_revision=expected_revision,
            ):
                session = explicit_session

        if session is None:
            ordered_sessions = await self._list_compatible_sessions(
                expected_catalog_revision=expected_revision
            )
            session = ordered_sessions[0] if ordered_sessions else None

        if session is None:
            created_id, _ = await self.create_query_session(
                project_id=project_id,
                session_name=session_name,
            )
            return await self._ensure_created_session_ready(
                created_id,
                project_id=project_id,
            )

        if session.status != QuerySessionStatus.ACTIVE:
            await self._ensure_session_active(session, project_id=project_id)
        return str(session.id)

    async def invalidate_reusable_sessions(
        self,
        project_id: UUID | str,
        *,
        reason: str = "Catalog structure changed",
    ) -> list[UUID]:
        self._validate_project_id(project_id)
        return await self._data_service.invalidate_reusable_sessions_async(reason=reason)
