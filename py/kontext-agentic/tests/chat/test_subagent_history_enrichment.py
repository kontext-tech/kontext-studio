"""Repairing old team snapshots with sub-agent detail on history load."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

import pytest

from kontext.agent import MessageRecord
from kontext.agentic.chat_handler import ChatHandler
from kontext.schema import (
    ChatMessage,
    ChatMessageSegment,
    ChatMessageStatus,
    ChatMessageType,
    ChatTextSegment,
    ChatToolCallSegment,
    RunTokenUsage,
    ToolCallStatus,
)


def _delegation_message(*, enriched: bool = False) -> ChatMessage:
    tool_call = ChatToolCallSegment(
        segment_type="tool_call",
        tool_call_id="tc-1",
        tool_name="delegate_task_to_member",
        tool_args={"member_id": "team-sql", "task": "query"},
        status=ToolCallStatus.COMPLETED,
        agent_name="SQL Agent" if enriched else None,
        usage=(
            RunTokenUsage(input_tokens=680, output_tokens=70, total_tokens=750)
            if enriched
            else None
        ),
    )
    segments: list[ChatMessageSegment] = [
        ChatMessageSegment(tool_call),
    ]
    if enriched:
        segments.append(
            ChatMessageSegment(
                ChatTextSegment(
                    segment_type="text",
                    content="SQL agent final answer",
                    parent_id="tc-1",
                )
            )
        )
    return ChatMessage(
        id="assistant-1",
        type=ChatMessageType.ASSISTANT,
        status=ChatMessageStatus.COMPLETED,
        segments=segments,
    )


def _system_message() -> ChatMessage:
    return ChatMessage(
        id="system-1",
        type=ChatMessageType.SYSTEM,
        status=ChatMessageStatus.COMPLETED,
        segments=[
            ChatMessageSegment(ChatTextSegment(segment_type="text", content="system prompt"))
        ],
    )


class FakeStore:
    def __init__(self, messages: list[ChatMessage], state_json: str | None = "blob") -> None:
        self.state_json = state_json
        self.records = [
            MessageRecord(session_id="session-1", message_json=message.model_dump_json(), seq=index)
            for index, message in enumerate(messages)
        ]
        self.loaded_state_for: list[str] = []
        self.replaced: list[MessageRecord] | None = None

    async def list_messages(self, session_id: str) -> list[MessageRecord]:
        _ = session_id
        return list(self.records)

    async def load_harness_state(self, session_id: str) -> str | None:
        self.loaded_state_for.append(session_id)
        return self.state_json

    async def replace_session_messages(self, session_id: str, records: list[MessageRecord]) -> None:
        _ = session_id
        self.replaced = list(records)
        self.records = list(records)


async def _load(store: FakeStore) -> list[ChatMessage]:
    return await ChatHandler().load_session_messages(
        chat_request=cast("Any", SimpleNamespace(session_id="session-1")),
        runtime_provider=cast("Any", SimpleNamespace()),
        project=cast("Any", SimpleNamespace(id="project-1")),
    )


@pytest.mark.asyncio
async def test_old_snapshot_is_enriched_from_harness_state_and_persisted() -> None:
    store = FakeStore([_system_message(), _delegation_message()])
    enriched = [_system_message(), _delegation_message(enriched=True)]

    with (
        patch("kontext.agentic.chat_handler.build_run_state_store", return_value=store),
        patch(
            "kontext.agentic.chat_handler.enrich_session_messages", return_value=enriched
        ) as enrich,
    ):
        messages = await _load(store)

    assert [message.type for message in messages] == [ChatMessageType.ASSISTANT]
    segments = messages[0].segments
    assert len(segments) == 2
    tool_call = segments[0].root
    assert isinstance(tool_call, ChatToolCallSegment)
    assert tool_call.usage is not None
    assert tool_call.usage.input_tokens == 680
    assert tool_call.agent_name == "SQL Agent"
    assert getattr(segments[1].root, "parent_id", None) == "tc-1"
    enrich.assert_called_once()
    assert store.loaded_state_for == ["session-1"]
    assert store.replaced is not None
    persisted = ChatMessage.model_validate_json(store.replaced[1].message_json)
    assert len(persisted.segments) == 2


@pytest.mark.asyncio
async def test_enriched_snapshot_skips_harness_state_read() -> None:
    store = FakeStore([_system_message(), _delegation_message(enriched=True)])

    with (
        patch("kontext.agentic.chat_handler.build_run_state_store", return_value=store),
        patch("kontext.agentic.chat_handler.enrich_session_messages") as enrich,
    ):
        messages = await _load(store)

    assert len(messages) == 1
    assert store.loaded_state_for == []
    enrich.assert_not_called()
    assert store.replaced is None


@pytest.mark.asyncio
async def test_failed_enrichment_keeps_original_snapshot() -> None:
    store = FakeStore([_system_message(), _delegation_message()])

    with (
        patch("kontext.agentic.chat_handler.build_run_state_store", return_value=store),
        patch("kontext.agentic.chat_handler.enrich_session_messages", return_value=None),
    ):
        messages = await _load(store)

    assert len(messages) == 1
    assert store.replaced is None
