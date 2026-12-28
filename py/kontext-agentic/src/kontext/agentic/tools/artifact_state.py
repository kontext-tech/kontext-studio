"""Artifact handle promotion and shared session-state helpers for toolkits."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from kontext.agentic.core import (
    RuntimeToolContext,
    SharedArtifactDescriptor,
    SharedSessionStore,
    ToolResultEntry,
    ToolResultSidecar,
    get_session_state,
    get_tool_sidecar,
)
from kontext.agentic.core import (
    link_artifact_to_session as helper_link_artifact_to_session,
)
from kontext.common.artifacts.provenance import build_data_identity_key
from kontext.schema import ArtifactProvenance, ArtifactType

from .toolkit_base import ToolkitBase

if TYPE_CHECKING:
    from kontext.schema import InlineData


class ArtifactStateMixin(ToolkitBase):
    """Artifact handles, promotion, and shared session state for toolkits."""

    async def link_artifact_to_session(
        self,
        artifact_id: str,
        artifact_type: ArtifactType,
        title: str | None = None,
        meta: dict[str, Any] | None = None,
        run_context: RuntimeToolContext | None = None,
        register_shared_descriptor: bool = True,
        sql: str | None = None,
        identity_key: str | None = None,
        row_count: int | None = None,
        column_names: list[str] | None = None,
        provenance: ArtifactProvenance | None = None,
    ) -> bool:
        """Link an artifact (data table, chart, notebook) to the current chat session.

        Args:
            artifact_id: The ID of the artifact (file ID)
            artifact_type: The type of artifact
            title: Optional display name for the artifact in the session
            meta: Optional metadata for the artifact
            run_context: Optional runtime context for session state
            provenance: Optional organizational provenance embedded into the
                persisted artifact meta (``meta["provenance"]``)

        Returns:
            True if linked successfully, False otherwise
        """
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

    def register_transient_artifact(
        self,
        payload: Any,
        artifact_type: ArtifactType,
        *,
        transient_id: str | None = None,
        title: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Register a local-run artifact payload under an explicit handle.

        The payload is stored once in the session's tool-result sidecar, keyed
        by the handle itself — never by a hash of its serialized form.
        """
        if transient_id is None:
            transient_id = str(uuid4())

        sidecar = self._tool_sidecar()
        if sidecar is None:
            self.logger.warning(
                "No tool-result sidecar active; artifact %s not retained (sid=%s)",
                transient_id,
                self.chat_session_id,
            )
            return transient_id

        sidecar.put(
            transient_id,
            ToolResultEntry(
                payload=payload,
                artifact_type=artifact_type.value,
                title=title,
                metadata=dict(metadata or {}),
            ),
        )

        return transient_id

    def get_transient_data(self, data_table_id: str) -> InlineData | None:
        """Retrieve a local transient data-table payload as typed ``InlineData``."""
        result = self.get_transient_artifact(data_table_id, artifact_type=ArtifactType.DATATABLE)
        if result is None:
            return None

        from kontext.schema import InlineData

        if isinstance(result, InlineData):
            return result

        return None

    def get_transient_artifact(
        self,
        artifact_id: str,
        *,
        artifact_type: ArtifactType | None = None,
    ) -> Any | None:
        """Retrieve a local-run artifact payload by explicit handle."""
        entry = self._sidecar_entry(artifact_id)
        if entry is None:
            return None

        if artifact_type is not None and entry.artifact_type != artifact_type.value:
            return None

        return entry.payload

    def _tool_sidecar(self) -> ToolResultSidecar | None:
        """Resolve the session's sidecar by chat-session id.

        Resolution goes through the session registry (not ``run_context``) so
        read-heavy tools that never receive a runtime context can still reach
        the run's sidecar.
        """
        return get_tool_sidecar(self.chat_session_id)

    def _sidecar_entry(self, artifact_id: str) -> ToolResultEntry | None:
        """Resolve a sidecar entry by handle (including alias chains)."""
        sidecar = self._tool_sidecar()
        return sidecar.get(artifact_id) if sidecar is not None else None

    async def resolve_data_table_id(
        self, data_table_id: str, run_context: RuntimeToolContext | None = None
    ) -> str:
        """Resolve a data handle to a durable data-table file ID."""
        from kontext.schema import InlineData

        payload = self.get_transient_data(data_table_id)
        resolved_id = await self.ensure_persistent_artifact(
            artifact_id=data_table_id,
            artifact_type=ArtifactType.DATATABLE,
            payload=payload,
            run_context=run_context,
            promote_artifact=self._promote_inline_data_file,
            title=(payload.title if payload else None),
        )
        if payload is not None and not isinstance(payload, InlineData):
            raise ValueError(
                f"Could not resolve valid InlineData from transient ID {data_table_id}"
            )
        return resolved_id

    async def ensure_persistent_artifact(
        self,
        artifact_id: str,
        artifact_type: ArtifactType,
        *,
        payload: Any | None = None,
        run_context: RuntimeToolContext | None = None,
        promote_artifact: Callable[..., Awaitable[str]],
        title: str | None = None,
        meta: dict[str, Any] | None = None,
        register_shared_descriptor: bool = True,
        sql: str | None = None,
        identity_key: str | None = None,
        row_count: int | None = None,
        column_names: list[str] | None = None,
        provenance: ArtifactProvenance | None = None,
    ) -> str:
        """Resolve or promote a local artifact handle into a durable artifact reference."""
        file_service = self.get_file_service()
        if file_service and await file_service.exists_by_id(
            project_id=self.project_id, file_id=artifact_id
        ):
            return artifact_id

        shared_id = self.resolve_shared_artifact_id(artifact_id, run_context=run_context)
        if shared_id:
            return shared_id

        promoted_id = self.get_promoted_artifact_id(artifact_id)
        if promoted_id:
            self.register_artifact_alias(artifact_id, promoted_id, run_context=run_context)
            return promoted_id

        payload = (
            payload
            if payload is not None
            else self.get_transient_artifact(artifact_id, artifact_type=artifact_type)
        )
        if payload is None:
            raise ValueError(
                f"{artifact_type.value} with ID '{artifact_id}' is not available in local run state or shared session state."
            )

        persisted_title = title or self.get_local_artifact_title(artifact_id) or "Untitled"
        persisted_id = await promote_artifact(
            payload, persisted_title, sql=sql, provenance=provenance
        )

        source_entry = self._sidecar_entry(artifact_id)
        if source_entry is not None:
            source_entry.durable_id = persisted_id
        self.register_artifact_alias(artifact_id, persisted_id, run_context=run_context)

        # Cache the promoted payload locally under its durable ID so same-run
        # consumers resolve it without a file-store round trip.
        with suppress(Exception):
            sidecar = self._tool_sidecar()
            if sidecar is not None:
                sidecar.put(
                    persisted_id,
                    ToolResultEntry(
                        payload=payload,
                        artifact_type=artifact_type.value,
                        title=persisted_title,
                        metadata=dict(source_entry.metadata) if source_entry else {},
                        durable_id=persisted_id,
                    ),
                )

        await self.link_artifact_to_session(
            artifact_id=persisted_id,
            artifact_type=artifact_type,
            title=persisted_title,
            meta=meta,
            run_context=run_context,
            register_shared_descriptor=register_shared_descriptor,
            sql=sql,
            identity_key=identity_key,
            row_count=row_count,
            column_names=column_names,
            provenance=provenance,
        )

        self.logger.info(
            "Promoted transient %s %s to durable artifact %s",
            artifact_type.value,
            artifact_id,
            persisted_id,
        )
        return persisted_id

    def get_promoted_artifact_id(self, artifact_id: str) -> str | None:
        """Return the durable ID a local handle was promoted to, if any."""
        entry = self._sidecar_entry(artifact_id)
        return entry.durable_id if entry is not None else None

    def get_local_artifact_title(self, artifact_id: str) -> str | None:
        """Return the local-run title recorded for a handle."""
        entry = self._sidecar_entry(artifact_id)
        return entry.title if entry is not None else None

    async def _promote_inline_data_file(
        self,
        payload: Any,
        name: str | None,
        *,
        sql: str | None = None,
        provenance: ArtifactProvenance | None = None,
    ) -> str:
        from kontext.schema import InlineData

        if not isinstance(payload, InlineData):
            raise ValueError("Only InlineData payloads can be promoted as data-table files.")

        file_service = self.get_file_service()
        if not file_service:
            raise ValueError("File service not available for artifact promotion")

        # Use the same canonical materialization path as the query job so the
        # promoted artifact carries a columnar row store and provenance,
        # regardless of which process promotes it.
        materialized_id = await file_service.materialize_inline_data(
            project_id=self.project_id,
            inline_data=payload,
            name=name or payload.title or "Untitled Data Table",
            session_id=self.session_id,
            chat_session_id=self.chat_session_id,
            sql=sql,
            provenance=provenance,
        )
        if materialized_id is None:
            raise ValueError("Inline data payload had no table to materialize.")
        return materialized_id

    def get_shared_session_store(
        self, run_context: RuntimeToolContext | None = None
    ) -> SharedSessionStore | None:
        """Return the typed shared session store for the current run context."""
        return SharedSessionStore.from_session_state(get_session_state(run_context))

    def build_data_identity_key(self, sql: str) -> str:
        """Build a stable result identity key from SQL and the toolkit execution scope."""
        return build_data_identity_key(
            sql,
            catalog_connection_id=self.catalog_connection_id,
            default_namespace=self.default_namespace,
            default_entity_id=self.default_entity_id,
            engine_type=self.engine_type,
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
        run_context: RuntimeToolContext | None = None,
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
        self, artifact_id: str, run_context: RuntimeToolContext | None = None
    ) -> SharedArtifactDescriptor | None:
        """Resolve a shared artifact descriptor by durable ID."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return None
        return store.get_artifact_descriptor(artifact_id)

    def resolve_shared_artifact_id(
        self,
        artifact_id: str,
        run_context: RuntimeToolContext | None = None,
    ) -> str | None:
        """Resolve a durable artifact ID from the shared session registry."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return None
        return store.resolve_artifact_id(artifact_id)

    def register_artifact_alias(
        self,
        alias_id: str,
        artifact_id: str,
        *,
        run_context: RuntimeToolContext | None = None,
    ) -> str | None:
        """Register a durable shared alias for a promoted local handle."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return None
        return store.register_artifact_alias(alias_id, artifact_id)

    def list_artifact_descriptors(
        self,
        run_context: RuntimeToolContext | None = None,
        artifact_type: ArtifactType | None = None,
    ) -> list[SharedArtifactDescriptor]:
        """List shared artifact descriptors for the current session."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return []
        return store.list_artifact_descriptors(artifact_type=artifact_type)

    def find_data_artifact_by_identity(
        self, identity_key: str, run_context: RuntimeToolContext | None = None
    ) -> SharedArtifactDescriptor | None:
        """Resolve a shared data-table artifact from the identity index."""
        store = self.get_shared_session_store(run_context)
        if store is None:
            return None
        return store.find_data_artifact_by_identity(identity_key)
