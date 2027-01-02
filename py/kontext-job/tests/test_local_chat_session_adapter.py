from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from kontext.jobs.local_adapters import LocalChatSessionService


@pytest.mark.asyncio
async def test_update_token_usage_forwards_cache_and_context_fields(monkeypatch) -> None:
    data_service = MagicMock()
    data_service.update_token_usage_async = AsyncMock()
    monkeypatch.setattr(
        "kontext.data.ChatSessionDataService",
        lambda project_id: data_service,
    )

    adapter = LocalChatSessionService(project_id="11111111-1111-1111-1111-111111111111")
    await adapter.update_token_usage(
        session_id="22222222-2222-2222-2222-222222222222",
        tokens_inbound=500,
        tokens_outbound=50,
        cache_read_tokens=400,
        context_tokens=12000,
        last_turn_tokens_inbound=500,
        last_turn_tokens_outbound=50,
        last_turn_cache_read_tokens=400,
    )

    data_service.update_token_usage_async.assert_awaited_once_with(
        session_id="22222222-2222-2222-2222-222222222222",
        tokens_inbound=500,
        tokens_outbound=50,
        cache_read_tokens=400,
        context_tokens=12000,
        last_turn_tokens_inbound=500,
        last_turn_tokens_outbound=50,
        last_turn_cache_read_tokens=400,
    )


@pytest.mark.asyncio
async def test_list_sessions_forwards_filters_to_data_service(monkeypatch) -> None:
    data_service = MagicMock()
    data_service.get_filtered_sessions_async = AsyncMock(return_value=MagicMock())
    monkeypatch.setattr(
        "kontext.data.ChatSessionDataService",
        lambda project_id: data_service,
    )

    adapter = LocalChatSessionService(project_id="11111111-1111-1111-1111-111111111111")
    result = await adapter.list_sessions("sales", 2, 10, "owner-1")

    assert result is data_service.get_filtered_sessions_async.return_value
    data_service.get_filtered_sessions_async.assert_awaited_once_with(
        "sales",
        2,
        10,
        "owner-1",
    )


@pytest.mark.asyncio
async def test_upsert_attachment_context_forwards_to_data_service(monkeypatch) -> None:
    context = MagicMock()
    data_service = MagicMock()
    data_service.upsert_attachment_context_async = AsyncMock(return_value=context)
    monkeypatch.setattr(
        "kontext.data.ChatSessionDataService",
        lambda project_id: data_service,
    )

    adapter = LocalChatSessionService(project_id="11111111-1111-1111-1111-111111111111")
    result = await adapter.upsert_attachment_context(
        "22222222-2222-2222-2222-222222222222",
        context,
    )

    assert result is context
    data_service.upsert_attachment_context_async.assert_awaited_once_with(
        "22222222-2222-2222-2222-222222222222",
        context,
    )


@pytest.mark.asyncio
async def test_update_and_delete_translate_not_found_error(monkeypatch) -> None:
    from kontext.common.exceptions import NotFoundError
    from kontext.data import ChatSessionNotFoundError

    data_service = MagicMock()
    data_service.update_session_async = AsyncMock(side_effect=ChatSessionNotFoundError("missing"))
    data_service.delete_session_async = AsyncMock(side_effect=ChatSessionNotFoundError("missing"))
    monkeypatch.setattr(
        "kontext.data.ChatSessionDataService",
        lambda project_id: data_service,
    )

    adapter = LocalChatSessionService(project_id="11111111-1111-1111-1111-111111111111")

    with pytest.raises(NotFoundError):
        await adapter.update_session(
            "22222222-2222-2222-2222-222222222222",
            MagicMock(),
            None,
        )
    with pytest.raises(NotFoundError):
        await adapter.delete_session(
            "22222222-2222-2222-2222-222222222222",
            None,
        )
