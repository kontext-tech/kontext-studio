"""Artifact session linking and shared descriptor helpers for toolkits."""

from __future__ import annotations

import inspect
from typing import Any

from kontext.agentic.core import (
    RuntimeToolContextProtocol,
    SharedArtifactDescriptor,
    SharedSessionStore,
    get_session_state,
)
from kontext.agentic.core import (
    link_artifact_to_session as helper_link_artifact_to_session,
)
from kontext.common.artifacts.provenance import build_data_identity_key
from kontext.schema import ArtifactProvenance, ArtifactType

from .toolkit_base import ToolkitBase


class ArtifactStateMixin(ToolkitBase):
    """Artifact session links and shared artifact metadata for toolkits."""

    async def link_artifact_to_session(
        self,
        artifact_id: str,
        artifact_type: ArtifactType,
        title: str | None = None,
        meta: dict[str, Any] | None = None,
        run_context: RuntimeToolContextProtocol | None = None,
        register_shared_descriptor: bool = True,
        sql: str | None = None,
        identity_key: str | None = None,
        row_count: int | None = None,
        column_names: list[str] | None = None,
        provenance: ArtifactProvenance | None = None,
    ) -> bool:
        """Link a user-facing artifact to the current chat session."""
        session_state = get_session_state(run_context)
        if register_shared_descriptor:
            self.upsert_artifact_descriptor(
                artifact_id=artifact_id,
                artifact_type=artifact_type,
                title=title,
                sql=sql,
                identity_key=identity_key,
                row_count=row_count,
                column_names=column_names,
                run_context=run_context,
            )

        chat_session_service = (
            self.runtime_provider.get_chat_session_service() if self.runtime_provider else None
        )
        return await helper_link_artifact_to_session(
            project_id=self.project_id,
            session_id=self.chat_session_id,
            artifact_id=artifact_id,
            artifact_type=artifact_type,
            title=title,
            meta=meta,
            session_state=session_state,
            chat_session_service=chat_session_service,
            register_shared_descriptor=False,
            provenance=provenance,
        )

    async def resolve_data_table_id(
        self, data_table_id: str, run_context: RuntimeToolContextProtocol | None = None
    ) -> str:
        """Return the durable data-table file ID after confirming it exists."""
        descriptor = self.get_artifact_descriptor(data_table_id, run_context=run_context)
        resolved_id = (
            descriptor.artifact_id
            if descriptor is not None and descriptor.artifact_type == ArtifactType.DATATABLE
            else data_table_id
        )
        file_service = self.get_file_service()
        if file_service and await file_service.exists_by_id(
            project_id=self.project_id, file_id=resolved_id
        ):
            return resolved_id

        raise ValueError(f"Data table with ID '{data_table_id}' not found.")

    async def promote_data_table_to_project(
        self, data_table_id: str, run_context: RuntimeToolContextProtocol | None = None
    ) -> str:
        """Move a session-workspace data table into project scope when supported."""
        _ = run_context
        file_service = self.get_file_service()
        if file_service is None:
            return data_table_id
        promoter = getattr(file_service, "promote_workspace_data_table", None)
        if not inspect.iscoroutinefunction(promoter):
            return data_table_id
        return await promoter(project_id=self.project_id, file_id=data_table_id)

    def get_shared_session_store(
        self, run_context: RuntimeToolContextProtocol | None = None
    ) -> SharedSessionStore | None:
        """Return the typed shared session store for the current run context."""
        return SharedSessionStore.from_session_state(get_session_state(run_context))

    def build_data_identity_key(
        self,
        sql: str,
        *,
        target_connection_id: str | None = None,
        engine_type: str | None = None,
    ) -> str:
        """Build a stable result identity key from SQL and the execution target."""
        return build_data_identity_key(
            sql,
            target_connection_id=target_connection_id,
            engine_type=engine_type,
        )

    def upsert_artifact_descriptor(
        self,
        *,
        artifact_id: str,
        artifact_type: ArtifactType,
        title: str | None = None,
        sql: str | None = None,
        identity_key: str | None = None,
        row_count: int | None = None,
        column_names: list[str] | None = None,
        run_context: RuntimeToolContextProtocol | None = None,
    ) -> SharedArtifactDescriptor | None:
        """Upsert a durable artifact descriptor into shared session state."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            self.logger.debug("RunContext not available, skipping shared artifact registration")
            return None

        return store.upsert_artifact_descriptor(
            artifact_id=artifact_id,
            artifact_type=artifact_type,
            title=title,
            sql=sql,
            identity_key=identity_key,
            row_count=row_count,
            column_names=column_names,
        )

    def get_artifact_descriptor(
        self,
        artifact_id: str,
        run_context: RuntimeToolContextProtocol | None = None,
    ) -> SharedArtifactDescriptor | None:
        """Return a shared artifact descriptor when this run has session state."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return None
        return store.get_artifact_descriptor(artifact_id)

    def resolve_shared_artifact_id(
        self,
        artifact_id: str,
        run_context: RuntimeToolContextProtocol | None = None,
    ) -> str | None:
        """Resolve a durable artifact ID from the shared session registry."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return None
        return store.resolve_artifact_id(artifact_id)

    def list_artifact_descriptors(
        self,
        run_context: RuntimeToolContextProtocol | None = None,
        artifact_type: ArtifactType | None = None,
    ) -> list[SharedArtifactDescriptor]:
        """List shared artifact descriptors for the current session."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return []
        return store.list_artifact_descriptors(artifact_type=artifact_type)

    def find_data_artifact_by_identity(
        self, identity_key: str, run_context: RuntimeToolContextProtocol | None = None
    ) -> SharedArtifactDescriptor | None:
        """Resolve a shared data-table artifact from the identity index."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return None
        return store.find_data_artifact_by_identity(identity_key)
