"""Chat-session orchestration and authorization workflows."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from kontext.data import (
    AgentRunStateDataService,
    ChatSessionDataService,
    ChatSessionNotFoundError,
)
from kontext.llm import resolve_model_selection
from kontext.schema import (
    ArtifactListResponse,
    ChatSessionModel,
    CreateChatSessionRequest,
    PaginatedChatSessionResponse,
    UpdateChatSessionRequest,
)

from ..adapters import extract_session_usage
from .errors import ChatServiceError
from .models import ChatAccessContext

logger = logging.getLogger(__name__)


def _user_id_str(access_context: ChatAccessContext) -> str | None:
    return str(access_context.user_id) if access_context.user_id else None


def _resolve_chat_session_data_service(
    *,
    project_id: UUID | str,
    chat_session_data_service: ChatSessionDataService | None = None,
) -> ChatSessionDataService:
    if chat_session_data_service is not None:
        return chat_session_data_service
    return ChatSessionDataService(project_id)


async def get_chat_session_resource(
    *,
    project_id: UUID,
    chat_session_id: UUID,
    chat_session_data_service: ChatSessionDataService | None = None,
) -> ChatSessionModel | None:
    if not project_id:
        return None

    service = _resolve_chat_session_data_service(
        project_id=project_id,
        chat_session_data_service=chat_session_data_service,
    )
    session = await service.get_session_by_id_async(chat_session_id)
    if session is None:
        return None
    return await _backfill_session_usage(
        service=service,
        project_id=project_id,
        session=session,
    )


async def _backfill_session_usage(
    *,
    service: ChatSessionDataService,
    project_id: UUID | str,
    session: ChatSessionModel,
) -> ChatSessionModel:
    """Fill latest-turn/context usage on sessions recorded before those fields existed.

    The numbers live in the harness's opaque session state, so recovery goes
    through the active harness adapter's optional usage-extractor capability;
    sessions whose state has no usage are returned unchanged.
    """
    if session.context_tokens is not None:
        return session
    if not (session.tokens_inbound or session.tokens_outbound):
        return session

    try:
        state_json = await AgentRunStateDataService(str(project_id)).load_harness_state(
            str(session.id)
        )
        if not state_json:
            return session
        snapshot = extract_session_usage(state_json)
    except Exception:
        logger.warning(
            "Failed to backfill token usage for chat session %s",
            session.id,
            exc_info=True,
        )
        return session
    if snapshot is None:
        return session

    changes: dict[str, Any] = {}
    if snapshot.context_tokens is not None:
        changes["context_tokens"] = snapshot.context_tokens
    if snapshot.last_turn_input_tokens is not None:
        changes["last_turn_tokens_inbound"] = snapshot.last_turn_input_tokens
    if snapshot.last_turn_output_tokens is not None:
        changes["last_turn_tokens_outbound"] = snapshot.last_turn_output_tokens
    if not changes:
        return session

    try:
        await service.update_token_usage_async(
            session_id=session.id,
            tokens_inbound=session.tokens_inbound or 0,
            tokens_outbound=session.tokens_outbound or 0,
            context_tokens=snapshot.context_tokens,
            last_turn_tokens_inbound=snapshot.last_turn_input_tokens,
            last_turn_tokens_outbound=snapshot.last_turn_output_tokens,
        )
    except Exception:
        logger.warning(
            "Failed to persist backfilled token usage for chat session %s",
            session.id,
            exc_info=True,
        )
        return session
    return session.model_copy(update=changes)


async def get_stream_chat_session(
    *,
    project_id: UUID | str,
    session_id: UUID | str,
    chat_session_data_service: ChatSessionDataService | None = None,
) -> ChatSessionModel:
    service = _resolve_chat_session_data_service(
        project_id=project_id,
        chat_session_data_service=chat_session_data_service,
    )
    session = await service.get_session_by_id_async(UUID(str(session_id)))
    if not session:
        raise ChatServiceError(404, f"Chat session {session_id} not found")
    return session


async def create_chat_session(
    *,
    request: CreateChatSessionRequest,
    access_context: ChatAccessContext,
    chat_session_data_service: ChatSessionDataService | None = None,
) -> ChatSessionModel:
    if not request.project_id:
        raise ChatServiceError(400, "Project ID is required")

    if access_context.project is None:
        raise ChatServiceError(400, "Project context required")

    if str(request.project_id) != str(access_context.project_id):
        raise ChatServiceError(403, "Project ID does not match authenticated context")

    service = _resolve_chat_session_data_service(
        project_id=access_context.project.id,
        chat_session_data_service=chat_session_data_service,
    )
    resolved_model_config = None
    if request.model_selection_id:
        try:
            resolved_model_config = (
                await resolve_model_selection(
                    selection_id=request.model_selection_id,
                    project_id=str(access_context.project.id),
                    auth_manager=access_context.auth_manager,
                )
            ).model_dump(exclude_none=True)
        except LookupError as exc:
            raise ChatServiceError(400, str(exc)) from exc

    return await service.create_session_async(
        request,
        _user_id_str(access_context),
        resolved_model_config=resolved_model_config,
    )


async def list_chat_sessions(
    *,
    project_id: UUID,
    filter_string: str | None,
    page_index: int,
    page_size: int,
    my_sessions_only: bool,
    access_context: ChatAccessContext,
    chat_session_data_service: ChatSessionDataService | None = None,
) -> PaginatedChatSessionResponse:
    service = _resolve_chat_session_data_service(
        project_id=project_id,
        chat_session_data_service=chat_session_data_service,
    )
    owner_filter = access_context.user_id if my_sessions_only else access_context.effective_owner_id
    return await service.get_filtered_sessions_async(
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
    chat_session_data_service: ChatSessionDataService | None = None,
) -> ChatSessionModel:
    if not access_context.resource:
        raise ChatServiceError(404, "Chat session not found")

    service = _resolve_chat_session_data_service(
        project_id=access_context.project_id,
        chat_session_data_service=chat_session_data_service,
    )
    try:
        resolved_model_config = None
        if request.model_selection_id:
            try:
                resolved_model_config = (
                    await resolve_model_selection(
                        selection_id=request.model_selection_id,
                        project_id=str(access_context.project_id),
                        auth_manager=access_context.auth_manager,
                    )
                ).model_dump(exclude_none=True)
            except LookupError as exc:
                raise ChatServiceError(400, str(exc)) from exc

        return await service.update_session_async(
            chat_session_id,
            request,
            _user_id_str(access_context),
            resolved_model_config=resolved_model_config,
        )
    except ChatSessionNotFoundError as exc:
        raise ChatServiceError(404, "Chat session not found") from exc


async def delete_chat_session(
    *,
    chat_session_id: UUID,
    access_context: ChatAccessContext,
    chat_session_data_service: ChatSessionDataService | None = None,
) -> None:
    if not access_context.resource:
        raise ChatServiceError(404, "Chat session not found")

    service = _resolve_chat_session_data_service(
        project_id=access_context.project_id,
        chat_session_data_service=chat_session_data_service,
    )
    try:
        await service.delete_session_async(chat_session_id, _user_id_str(access_context))
    except ChatSessionNotFoundError as exc:
        raise ChatServiceError(404, "Chat session not found") from exc


async def get_chat_session_artifacts(
    *,
    chat_session_id: UUID,
    project_id: UUID,
    chat_session_data_service: ChatSessionDataService | None = None,
) -> ArtifactListResponse:
    service = _resolve_chat_session_data_service(
        project_id=project_id,
        chat_session_data_service=chat_session_data_service,
    )
    artifacts = await service.get_session_artifacts_async(chat_session_id)
    return ArtifactListResponse(artifacts=artifacts)
