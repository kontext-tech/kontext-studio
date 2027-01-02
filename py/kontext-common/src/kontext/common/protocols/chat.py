"""Chat session contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from kontext.schema import (
    ArtifactType,
    ChatAttachmentContext,
    ChatSessionArtifactModel,
    ChatSessionModel,
    CreateChatSessionRequest,
    PaginatedChatSessionResponse,
    UpdateChatSessionRequest,
)


class ChatSessionServiceProtocol(Protocol):
    """Protocol defining the interface for chat session persistence."""

    async def create_session(
        self, request: CreateChatSessionRequest, user_id: str | None
    ) -> ChatSessionModel: ...

    async def get_session(self, session_id: str) -> ChatSessionModel | None: ...

    async def list_sessions(
        self,
        filter_string: str | None,
        page_index: int,
        page_size: int,
        user_id: str | None,
    ) -> PaginatedChatSessionResponse: ...

    async def update_session(
        self, session_id: str, request: UpdateChatSessionRequest, user_id: str | None
    ) -> ChatSessionModel: ...

    async def delete_session(self, session_id: str, user_id: str | None) -> None: ...

    async def get_attachment_context(self, session_id: str) -> ChatAttachmentContext | None: ...

    async def upsert_attachment_context(
        self, session_id: str, context: ChatAttachmentContext
    ) -> ChatAttachmentContext: ...

    async def list_artifacts(self, session_id: str) -> list[ChatSessionArtifactModel]: ...

    async def add_artifact(
        self, session_id: str, artifact: ChatSessionArtifactModel
    ) -> ChatSessionArtifactModel: ...

    async def upsert_artifact(
        self,
        session_id: str,
        artifact_id: str,
        artifact_type: ArtifactType,
        title: str | None,
        meta: dict[str, Any] | None = None,
    ) -> ChatSessionArtifactModel: ...

    async def update_token_usage(
        self,
        session_id: str,
        tokens_inbound: int,
        tokens_outbound: int,
        *,
        cache_read_tokens: int | None = None,
        context_tokens: int | None = None,
        last_turn_tokens_inbound: int | None = None,
        last_turn_tokens_outbound: int | None = None,
        last_turn_cache_read_tokens: int | None = None,
    ) -> None: ...

    async def record_token_usage_delta(
        self,
        session_id: str,
        *,
        previous_inbound: int,
        previous_outbound: int,
        current_inbound: int,
        current_outbound: int,
        model_selection_id: str | None = None,
        job_run_id: str | None = None,
        consumed_at: datetime | None = None,
    ) -> None: ...
