"""Chat-session orchestration and authorization workflows."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from uuid import UUID

from kontext.common.exceptions import NotFoundError
from kontext.schema import (
    ArtifactListResponse,
    ChatSessionModel,
    CreateChatSessionRequest,
    PaginatedChatSessionResponse,
    UpdateChatSessionRequest,
)

from .chat_context import ChatAccessContext
from .errors import ChatServiceError

if TYPE_CHECKING:
    from kontext.common.protocols import ChatSessionServiceProtocol

logger = logging.getLogger(__name__)


def _user_id_str(access_context: ChatAccessContext) -> str | None:
    return str(access_context.user_id) if access_context.user_id else None


async def get_chat_session_resource(
    *,
    chat_session_id: UUID,
    chat_session_service: ChatSessionServiceProtocol,
) -> ChatSessionModel | None:
    return await chat_session_service.get_session(str(chat_session_id))


async def load_chat_session(
    *,
    chat_session_id: UUID | str,
    chat_session_service: ChatSessionServiceProtocol | None,
) -> ChatSessionModel | None:
    """Load a chat session through the runtime provider capability.

    A missing chat-session capability returns ``None``; provider errors
    propagate to the caller instead of bypassing the provider with local
    storage access.
    """
    if chat_session_service is None:
        return None
    return await chat_session_service.get_session(str(chat_session_id))


async def create_chat_session(
    *,
    request: CreateChatSessionRequest,
    access_context: ChatAccessContext,
    chat_session_service: ChatSessionServiceProtocol,
) -> ChatSessionModel:
    if not request.project_id:
        raise ChatServiceError(400, "Project ID is required")

    if access_context.project is None:
        raise ChatServiceError(400, "Project context required")

    if str(request.project_id) != str(access_context.project_id):
        raise ChatServiceError(403, "Project ID does not match authenticated context")

    return await chat_session_service.create_session(
        request,
        _user_id_str(access_context),
    )


async def list_chat_sessions(
    *,
    filter_string: str | None,
    page_index: int,
    page_size: int,
    my_sessions_only: bool,
    access_context: ChatAccessContext,
    chat_session_service: ChatSessionServiceProtocol,
) -> PaginatedChatSessionResponse:
    owner_filter = access_context.user_id if my_sessions_only else access_context.effective_owner_id
    return await chat_session_service.list_sessions(
        filter_string,
        page_index,
        page_size,
        str(owner_filter) if owner_filter else None,
    )


async def update_chat_session(
    *,
    chat_session_id: UUID,
    request: UpdateChatSessionRequest,
    access_context: ChatAccessContext,
    chat_session_service: ChatSessionServiceProtocol,
) -> ChatSessionModel:
    if not access_context.resource:
        raise ChatServiceError(404, "Chat session not found")

    try:
        return await chat_session_service.update_session(
            str(chat_session_id),
            request,
            _user_id_str(access_context),
        )
    except NotFoundError as exc:
        raise ChatServiceError(404, "Chat session not found") from exc


async def delete_chat_session(
    *,
    chat_session_id: UUID,
    access_context: ChatAccessContext,
    chat_session_service: ChatSessionServiceProtocol,
) -> None:
    if not access_context.resource:
        raise ChatServiceError(404, "Chat session not found")

    try:
        await chat_session_service.delete_session(
            str(chat_session_id),
            _user_id_str(access_context),
        )
    except NotFoundError as exc:
        raise ChatServiceError(404, "Chat session not found") from exc


async def get_chat_session_artifacts(
    *,
    chat_session_id: UUID,
    chat_session_service: ChatSessionServiceProtocol,
) -> ArtifactListResponse:
    artifacts = await chat_session_service.list_artifacts(str(chat_session_id))
    return ArtifactListResponse(artifacts=artifacts)
