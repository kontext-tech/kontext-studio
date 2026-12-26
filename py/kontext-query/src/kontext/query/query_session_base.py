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

from kontext.common.protocols import IQuerySessionServiceProtocol
from kontext.common.query.session_compatibility import (
    is_session_compatible,
    parse_query_engine_type,
    sort_sessions_by_preference,
)
from kontext.data import QuerySessionDataService
from kontext.schema import (
    QueryEngineType,
    QuerySessionModel,
    QuerySessionStatus,
)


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

    @staticmethod
    def _coerce_engine_type(
        engine_type: QueryEngineType | str | None,
    ) -> QueryEngineType | None:
        if engine_type is None:
            return None
        if isinstance(engine_type, QueryEngineType):
            return engine_type
        return parse_query_engine_type(str(engine_type))

    def _reuse_owner_filter(self) -> str | None:
        """Owner filter applied when listing reusable sessions (None = any)."""
        return None

    async def _list_compatible_sessions(
        self,
        *,
        catalog_connection_id: UUID | str | None = None,
        default_namespace: str | None = None,
        default_entity_id: UUID | str | None = None,
        engine_type: QueryEngineType | str | None = None,
        expected_catalog_revision: str | None = None,
    ) -> list[QuerySessionModel]:
        sessions, _ = await asyncio.to_thread(
            self._data_service.list_sessions_by_status,
            self._reuse_owner_filter(),
            [QuerySessionStatus.ACTIVE, QuerySessionStatus.INITIALIZING],
            self._optional_str(catalog_connection_id),
            default_namespace,
            1,
            100,
            False,
        )
        compatible_sessions = [
            candidate
            for candidate in sessions
            if is_session_compatible(
                candidate,
                catalog_connection_id=catalog_connection_id,
                default_namespace=default_namespace,
                default_entity_id=default_entity_id,
                engine_type=engine_type,
                expected_catalog_revision=expected_catalog_revision,
            )
        ]
        return sort_sessions_by_preference(compatible_sessions)

    async def _resolve_expected_catalog_revision(
        self,
        *,
        catalog_connection_id: UUID | str | None,
        session_id: UUID | str | None,
    ) -> str | None:
        """Resolve the catalog revision a reusable session must match.

        Prefers the connection passed with the request; falls back to the
        session's own connection when only a session id is supplied.
        """
        connection_id = catalog_connection_id
        if connection_id is None and session_id:
            existing = await self.get_query_session(session_id, self._project_id)
            if existing is not None:
                connection_id = existing.catalog_connection_id
        if connection_id is None:
            return None
        return await self._data_service.get_catalog_revision_async(connection_id)

    async def set_catalog_revision(self, session_id: UUID | str, revision: str | None) -> bool:
        """Record the catalog revision a session materialized."""
        return await self._data_service.set_catalog_revision_async(session_id, revision)

    async def get_most_recent_active_session(
        self,
        project_id: UUID | str,
        catalog_connection_id: UUID | str | None = None,
        default_namespace: str | None = None,
        engine_type: str | None = None,
    ) -> QuerySessionModel | None:
        self._validate_project_id(project_id)
        ordered_sessions = await self._list_compatible_sessions(
            catalog_connection_id=catalog_connection_id,
            default_namespace=default_namespace,
            engine_type=engine_type,
        )
        return ordered_sessions[0] if ordered_sessions else None

    async def _ensure_created_session_ready(
        self,
        session_id: str,
        *,
        project_id: UUID | str,
        catalog_connection_id: UUID | str | None,
        default_namespace: str | None,
        default_entity_id: UUID | str | None,
    ) -> str:
        """Hook: make a newly created session usable (default: nothing to do)."""
        del project_id, catalog_connection_id, default_namespace, default_entity_id
        return session_id

    async def _ensure_session_active(
        self,
        session: QuerySessionModel,
        *,
        project_id: UUID | str,
        catalog_connection_id: UUID | str | None,
        default_namespace: str | None,
        default_entity_id: UUID | str | None,
    ) -> None:
        """Hook: bring a reused non-active session to ACTIVE (default: no-op)."""
        del session, project_id, catalog_connection_id, default_namespace, default_entity_id

    async def get_or_create_session(
        self,
        project_id: UUID | str,
        session_id: UUID | str | None = None,
        catalog_connection_id: UUID | str | None = None,
        default_namespace: str | None = None,
        default_entity_id: UUID | str | None = None,
        session_name: str | None = None,
        engine_type: str | None = None,
    ) -> str:
        self._validate_project_id(project_id)
        session = None
        expected_revision = await self._resolve_expected_catalog_revision(
            catalog_connection_id=catalog_connection_id, session_id=session_id
        )

        if session_id:
            explicit_session = await self.get_query_session(session_id, project_id)
            if explicit_session and is_session_compatible(
                explicit_session,
                expected_session_id=session_id,
                catalog_connection_id=catalog_connection_id,
                default_namespace=default_namespace,
                default_entity_id=default_entity_id,
                engine_type=engine_type,
                expected_catalog_revision=expected_revision,
            ):
                session = explicit_session

        if session is None:
            ordered_sessions = await self._list_compatible_sessions(
                catalog_connection_id=catalog_connection_id,
                default_namespace=default_namespace,
                default_entity_id=default_entity_id,
                engine_type=engine_type,
                expected_catalog_revision=expected_revision,
            )
            session = ordered_sessions[0] if ordered_sessions else None

        if session is None:
            created_id, _ = await self.create_query_session(
                project_id=project_id,
                catalog_connection_id=catalog_connection_id,
                default_namespace=default_namespace,
                default_entity_id=default_entity_id,
                session_name=session_name,
                persistent=True,
                engine_type=engine_type,
            )
            return await self._ensure_created_session_ready(
                created_id,
                project_id=project_id,
                catalog_connection_id=catalog_connection_id,
                default_namespace=default_namespace,
                default_entity_id=default_entity_id,
            )

        if session.status != QuerySessionStatus.ACTIVE:
            await self._ensure_session_active(
                session,
                project_id=project_id,
                catalog_connection_id=catalog_connection_id,
                default_namespace=default_namespace,
                default_entity_id=default_entity_id,
            )
        return str(session.id)

    async def invalidate_sessions_for_catalog_connection(
        self,
        project_id: UUID | str,
        connection_id: UUID | str,
        *,
        reason: str = "Catalog structure changed",
    ) -> list[UUID]:
        self._validate_project_id(project_id)
        return await self._data_service.invalidate_sessions_for_catalog_connection_async(
            connection_id,
            reason=reason,
        )
