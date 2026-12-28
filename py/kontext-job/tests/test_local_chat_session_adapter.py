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
