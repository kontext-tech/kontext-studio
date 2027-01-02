from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from kontext.agentic.chat.chat_context import ChatAccessContext
from kontext.agentic.chat.errors import ChatServiceError
from kontext.agentic.chat.sessions import (
    create_chat_session,
    delete_chat_session,
    get_chat_session_artifacts,
    get_chat_session_resource,
    list_chat_sessions,
    load_chat_session,
    update_chat_session,
)
from kontext.common.exceptions import NotFoundError
from kontext.schema import ChatSessionModel, ProjectModel

SESSION_ID = "c5dcdeff-aba0-43e0-95a4-b60074a01381"


@pytest.mark.asyncio
async def test_load_chat_session_uses_provider_service():
    session = cast(ChatSessionModel, object())
    service = AsyncMock()
    service.get_session.return_value = session

    result = await load_chat_session(
        chat_session_id=SESSION_ID,
        chat_session_service=service,
    )

    assert result is session
    service.get_session.assert_awaited_once_with(SESSION_ID)


@pytest.mark.asyncio
async def test_load_chat_session_propagates_provider_errors():
    service = AsyncMock()
    service.get_session.side_effect = RuntimeError("service unavailable")

    with pytest.raises(RuntimeError, match="service unavailable"):
        await load_chat_session(
            chat_session_id=SESSION_ID,
            chat_session_service=service,
        )


@pytest.mark.asyncio
async def test_load_chat_session_returns_none_without_provider_capability():
    result = await load_chat_session(
        chat_session_id=SESSION_ID,
        chat_session_service=None,
    )

    assert result is None


@pytest.mark.asyncio
async def test_get_chat_session_resource_uses_provider_service():
    session = cast(ChatSessionModel, object())
    service = AsyncMock()
    service.get_session.return_value = session
    session_id = uuid4()

    result = await get_chat_session_resource(
        chat_session_id=session_id,
        chat_session_service=service,
    )

    assert result is session
    service.get_session.assert_awaited_once_with(str(session_id))


@pytest.mark.asyncio
async def test_create_chat_session_delegates_to_provider_service():
    project_id = uuid4()
    user_id = uuid4()
    session = cast(ChatSessionModel, object())
    service = AsyncMock()
    service.create_session.return_value = session
    request = MagicMock()
    request.project_id = str(project_id)
    access_context = ChatAccessContext(
        project_id=project_id,
        user_id=user_id,
        project=cast(ProjectModel, SimpleNamespace(id=str(project_id))),
    )

    result = await create_chat_session(
        request=request,
        access_context=access_context,
        chat_session_service=service,
    )

    assert result is session
    service.create_session.assert_awaited_once_with(request, str(user_id))


@pytest.mark.asyncio
async def test_list_chat_sessions_delegates_to_provider_service():
    project_id = uuid4()
    user_id = uuid4()
    service = AsyncMock()
    service.list_sessions.return_value = MagicMock()
    access_context = ChatAccessContext(
        project_id=project_id,
        user_id=user_id,
    )

    result = await list_chat_sessions(
        filter_string="sales",
        page_index=2,
        page_size=10,
        my_sessions_only=True,
        access_context=access_context,
        chat_session_service=service,
    )

    assert result is service.list_sessions.return_value
    service.list_sessions.assert_awaited_once_with("sales", 2, 10, str(user_id))


@pytest.mark.asyncio
async def test_update_chat_session_maps_provider_not_found_to_chat_error():
    service = AsyncMock()
    service.update_session.side_effect = NotFoundError("Chat session not found")
    access_context = ChatAccessContext(
        project_id=uuid4(),
        resource=cast(ChatSessionModel, object()),
    )

    with pytest.raises(ChatServiceError) as exc_info:
        await update_chat_session(
            chat_session_id=uuid4(),
            request=MagicMock(),
            access_context=access_context,
            chat_session_service=service,
        )

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_delete_chat_session_maps_provider_not_found_to_chat_error():
    service = AsyncMock()
    service.delete_session.side_effect = NotFoundError("Chat session not found")
    access_context = ChatAccessContext(
        project_id=uuid4(),
        resource=cast(ChatSessionModel, object()),
    )

    with pytest.raises(ChatServiceError) as exc_info:
        await delete_chat_session(
            chat_session_id=uuid4(),
            access_context=access_context,
            chat_session_service=service,
        )

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_get_chat_session_artifacts_delegates_to_provider_service():
    session_id = uuid4()
    service = AsyncMock()
    service.list_artifacts.return_value = []

    result = await get_chat_session_artifacts(
        chat_session_id=session_id,
        chat_session_service=service,
    )

    assert result.artifacts == []
    service.list_artifacts.assert_awaited_once_with(str(session_id))
