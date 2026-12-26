"""Auth-aware runtime adapter over canonical query application services."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID

from kontext.data import QuerySessionDataService
from kontext.schema import (
    CreateQuerySessionRequest,
    QueryExecRequest,
    QueryResponse,
    QuerySessionModel,
    QuerySessionStatus,
    SessionInitRequest,
    TriggerActorModel,
    UpdateQuerySessionRequest,
)

from .context import QueryAccessContext
from .execution import execute_query_sync
from .query_session_base import BaseQuerySessionService
from .sessions import (
    create_query_session,
    delete_query_session,
    initialize_session_sync,
    update_query_session,
)


class AuthorizedRuntimeQuerySessionService(BaseQuerySessionService):
    """Runtime query-session service that reuses canonical backend logic."""

    def __init__(
        self,
        *,
        access_context: QueryAccessContext,
    ) -> None:
        self._access_context = access_context
        self._project_id = str(access_context.project_id)
        self._data_service = QuerySessionDataService(self._project_id)

    def _with_resource(self, resource: QuerySessionModel | None) -> QueryAccessContext:
        return replace(self._access_context, resource=resource)

    def _owner_filter_for_lookup(self) -> str | None:
        if self._access_context.effective_owner_id:
            return str(self._access_context.effective_owner_id)
        return None

    def _reuse_owner_filter(self) -> str:
        return str(self._access_context.user_id)

    async def _ensure_created_session_ready(
        self,
        session_id: str,
        *,
        project_id: UUID | str,
        catalog_connection_id: UUID | str | None,
        default_namespace: str | None,
        default_entity_id: UUID | str | None,
    ) -> str:
        session = await self.get_query_session(session_id, project_id)
        if session is None:
            raise RuntimeError("Failed to create or resolve query session.")
        if session.status != QuerySessionStatus.ACTIVE:
            await self._ensure_session_active(
                session,
                project_id=project_id,
                catalog_connection_id=catalog_connection_id,
                default_namespace=default_namespace,
                default_entity_id=default_entity_id,
            )
        return str(session.id)

    async def _ensure_session_active(
        self,
        session: QuerySessionModel,
        *,
        project_id: UUID | str,
        catalog_connection_id: UUID | str | None,
        default_namespace: str | None,
        default_entity_id: UUID | str | None,
    ) -> None:
        if session.status == QuerySessionStatus.ACTIVE:
            return
        init_response = await initialize_session_sync(
            request=SessionInitRequest(
                session_id=str(session.id),
                project_id=str(project_id),
                catalog_connection_id=self._optional_str(catalog_connection_id),
                default_namespace=default_namespace,
                default_entity_id=self._optional_str(default_entity_id),
                persistent=True,
            ),
            access_context=self._access_context,
        )
        if not init_response.success:
            raise RuntimeError(init_response.error_message or "Failed to initialize query session.")

    async def get_query_session(
        self, session_id: UUID | str, project_id: UUID | str
    ) -> QuerySessionModel | None:
        self._validate_project_id(project_id)
        session = self._data_service.get_session(
            str(session_id),
            owner_id=self._owner_filter_for_lookup(),
        )
        return session

    async def create_query_session(
        self,
        project_id: UUID | str,
        catalog_connection_id: UUID | str | None = None,
        default_namespace: str | None = None,
        default_entity_id: UUID | str | None = None,
        session_name: str | None = None,
        persistent: bool = True,
        engine_type: str | None = None,
    ) -> tuple[str, str | None]:
        self._validate_project_id(project_id)
        session = await create_query_session(
            request=CreateQuerySessionRequest(
                project_id=str(project_id),
                catalog_connection_id=self._optional_str(catalog_connection_id),
                default_namespace=default_namespace,
                default_entity_id=self._optional_str(default_entity_id),
                session_name=session_name,
                is_persistent=persistent,
                engine_type=self._coerce_engine_type(engine_type),
            ),
            access_context=self._access_context,
        )
        return str(session.id), None

    async def close_query_session(self, session_id: UUID | str, project_id: UUID | str) -> bool:
        self._validate_project_id(project_id)
        resource = await self.get_query_session(session_id, project_id)
        if resource is None:
            return False

        await delete_query_session(
            session_id=UUID(str(session_id)),
            access_context=self._with_resource(resource),
        )
        return True

    async def execute_sql_with_session_management(
        self,
        project_id: UUID | str,
        sql_query: str,
        session_id: UUID | str | None = None,
        catalog_connection_id: UUID | str | None = None,
        default_namespace: str | None = None,
        default_entity_id: UUID | str | None = None,
        query_timeout_seconds: int | None = None,
        triggered_by: TriggerActorModel | None = None,
        chat_session_id: UUID | str | None = None,
        parent_run_id: UUID | str | None = None,
        store_result_as_resource: bool = False,
        store_result_threshold_rows: int | None = None,
        store_result_name: str | None = None,
        engine_type: str | None = None,
    ) -> QueryResponse:
        self._validate_project_id(project_id)
        effective_session_id = await self.get_or_create_session(
            project_id=project_id,
            session_id=session_id,
            catalog_connection_id=catalog_connection_id,
            default_namespace=default_namespace,
            default_entity_id=default_entity_id,
            session_name="Agent Session",
            engine_type=engine_type,
        )
        return await execute_query_sync(
            request=QueryExecRequest(
                project_id=str(project_id),
                session_id=effective_session_id,
                sql_query=sql_query,
                query_timeout_seconds=query_timeout_seconds,
                triggered_by=triggered_by,
                chat_session_id=self._optional_str(chat_session_id),
                parent_run_id=self._optional_str(parent_run_id),
                store_result_as_resource=store_result_as_resource,
                store_result_threshold_rows=store_result_threshold_rows,
                store_result_name=store_result_name,
            ),
            access_context=self._access_context,
        )

    async def update_query_session(
        self,
        session_id: UUID | str,
        project_id: UUID | str,
        session_name: str | None = None,
        status: QuerySessionStatus | None = None,
        metadata: str | None = None,
        database_size_bytes: int | None = None,
    ) -> QuerySessionModel | None:
        self._validate_project_id(project_id)
        resource = await self.get_query_session(session_id, project_id)
        if resource is None:
            return None

        return update_query_session(
            session_id=UUID(str(session_id)),
            request=UpdateQuerySessionRequest(
                session_name=session_name,
                status=status,
                metadata=metadata,
                database_size_bytes=database_size_bytes,
            ),
            access_context=self._with_resource(resource),
        )
