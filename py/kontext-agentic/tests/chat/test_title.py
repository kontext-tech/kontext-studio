from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest

from kontext.agentic.chat.title import (
    apply_generated_session_title,
    build_title_request,
    generate_session_title,
    sanitize_title,
)
from kontext.agentic.chat.workflow import stream_agent_response
from kontext.common.contracts import (
    ModelCompleted,
    ModelFailed,
    ModelRequest,
    ModelStreamEvent,
    ModelUsage,
    TextDelta,
    TextPart,
)
from kontext.schema import (
    ChatSessionModel,
    ChatSessionTitleSource,
    EventData,
    RunEvent,
    RunTokenUsage,
    RunUsageEventData,
    SessionTitleChangedEventData,
    SimpleRunEvent,
    UpdateChatSessionRequest,
)

SESSION_ID = "c5dcdeff-aba0-43e0-95a4-b60074a01381"
PROJECT_ID = "c1658a20-3558-4f89-b719-9573ef5e271b"
USER_ID = "f0b3d4a7-5b5a-4e55-9e7d-9a3f4b1f2c11"


class _FakeModelClient:
    def __init__(self, events: list[ModelStreamEvent]) -> None:
        self.events = events
        self.requests: list[ModelRequest] = []

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]:
        self.requests.append(request)
        for event in self.events:
            yield event


class _FakeChatSessionService:
    def __init__(self, session: ChatSessionModel) -> None:
        self.session = session
        self.updated: list[tuple[str, UpdateChatSessionRequest, str | None]] = []

    async def get_session(self, session_id: str) -> ChatSessionModel | None:
        _ = session_id
        return self.session

    async def list_artifacts(self, session_id: str) -> list:
        return []

    async def list_sessions(
        self,
        filter_string: str | None,
        page_index: int,
        page_size: int,
        user_id: str | None,
    ):
        raise NotImplementedError

    async def upsert_attachment_context(self, session_id: str, context):
        raise NotImplementedError

    async def get_attachment_context(self, session_id: str):
        _ = session_id
        return None

    async def create_session(self, request, user_id: str | None):
        raise NotImplementedError

    async def delete_session(self, session_id: str, user_id: str | None) -> None:
        raise NotImplementedError

    async def add_artifact(self, session_id: str, artifact):
        raise NotImplementedError

    async def upsert_artifact(
        self,
        session_id: str,
        artifact_id: str,
        artifact_type,
        title: str | None,
        meta: dict | None = None,
    ):
        raise NotImplementedError

    async def update_session(
        self, session_id: str, request: UpdateChatSessionRequest, user_id: str | None
    ) -> ChatSessionModel:
        self.updated.append((session_id, request, user_id))
        updates: dict[str, object] = {}
        if request.session_name is not None:
            updates["session_name"] = request.session_name
            updates["title_source"] = request.title_source or ChatSessionTitleSource.USER
        elif request.title_source is not None:
            updates["title_source"] = request.title_source
        self.session = self.session.model_copy(update=updates)
        return self.session

    async def record_token_usage_delta(self, *args, **kwargs):
        _ = args, kwargs
        return None

    async def update_token_usage(  # type: ignore[override]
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
    ) -> None:
        updates: dict[str, object] = {
            "tokens_inbound": tokens_inbound,
            "tokens_outbound": tokens_outbound,
        }
        optional = {
            "cache_read_tokens": cache_read_tokens,
            "context_tokens": context_tokens,
            "last_turn_tokens_inbound": last_turn_tokens_inbound,
            "last_turn_tokens_outbound": last_turn_tokens_outbound,
            "last_turn_cache_read_tokens": last_turn_cache_read_tokens,
        }
        updates.update({key: value for key, value in optional.items() if value is not None})
        self.session = self.session.model_copy(update=updates)


class _FakeAgent:
    def __init__(self, events: list[SimpleRunEvent], model_client: _FakeModelClient) -> None:
        self.events = events
        self.model_client = model_client

    def bind_current_execution_run_id(self, _run_id: str | None) -> None:
        return None

    async def stream_response(self, message: str, **_kwargs) -> AsyncIterator[SimpleRunEvent]:
        _ = message
        for event in self.events:
            yield event


def _chat_session(*, title_source: ChatSessionTitleSource = ChatSessionTitleSource.SEED):
    return ChatSessionModel(
        id=SESSION_ID,
        project_id=PROJECT_ID,
        session_name="Show me sales by region",
        title_source=title_source,
        owner_id=USER_ID,
        date_created=datetime.now(UTC),
        is_deleted=False,
    )


def test_sanitize_title_strips_formatting_and_bounds_length():
    assert sanitize_title('  "Sales Overview"\n') == "Sales Overview"
    assert sanitize_title("Title: Q4 Revenue Trends.") == "Q4 Revenue Trends"
    assert sanitize_title("**Top Customers**") == "Top Customers"
    assert sanitize_title("\n\nSecond line") == "Second line"
    assert sanitize_title("   ") is None
    assert sanitize_title("...") is None

    long_title = sanitize_title("word " * 30)
    assert long_title is not None
    assert len(long_title) <= 60
    assert long_title.endswith("…")


def test_build_title_request_includes_both_sides_of_the_exchange():
    request = build_title_request("How did sales do?", "Sales grew 12%.")

    assert request.max_tokens == 48
    assert request.system
    first_part = request.messages[0].parts[0]
    assert isinstance(first_part, TextPart)
    assert "User: How did sales do?" in first_part.text
    assert "Assistant: Sales grew 12%." in first_part.text


@pytest.mark.asyncio
async def test_generate_session_title_returns_sanitized_title_and_usage():
    client = _FakeModelClient(
        [
            TextDelta(text='"Sales Overview"'),
            ModelUsage(input_tokens=25, output_tokens=5),
            ModelCompleted(stop_reason="stop"),
        ]
    )

    result = await generate_session_title(
        model_client=client,
        user_message="How did sales do?",
        assistant_message="Sales grew 12%.",
    )

    assert result.title == "Sales Overview"
    assert result.usage is not None
    assert (result.usage.input_tokens, result.usage.output_tokens) == (25, 5)


@pytest.mark.asyncio
async def test_generate_session_title_fails_soft_on_model_failure():
    client = _FakeModelClient([ModelFailed(message="rate limited", kind="rate_limit")])

    result = await generate_session_title(
        model_client=client,
        user_message="How did sales do?",
        assistant_message="",
    )

    assert result.title is None


@pytest.mark.asyncio
async def test_apply_generated_session_title_updates_seeded_session():
    session = _chat_session()
    service = _FakeChatSessionService(session)
    client = _FakeModelClient(
        [
            TextDelta(text="Sales Overview"),
            ModelUsage(input_tokens=25, output_tokens=5),
            ModelCompleted(stop_reason="stop"),
        ]
    )

    event, usage = await apply_generated_session_title(
        model_client=client,
        chat_session_service=service,
        session_id=SESSION_ID,
        user_id=USER_ID,
        user_message="How did sales do?",
        assistant_message="Sales grew 12%.",
    )

    assert service.updated[0][0] == SESSION_ID
    assert service.updated[0][1].session_name == "Sales Overview"
    assert service.updated[0][1].title_source == ChatSessionTitleSource.AUTO
    assert service.updated[0][2] == USER_ID
    assert service.session.title_source == ChatSessionTitleSource.AUTO
    assert usage is not None
    assert event is not None
    assert event.event_type == RunEvent.SESSIONTITLECHANGED
    assert event.event_data is not None
    payload = event.event_data.root
    assert isinstance(payload, SessionTitleChangedEventData)
    assert payload.title == "Sales Overview"
    assert payload.usage is not None
    assert (payload.usage.input_tokens, payload.usage.output_tokens) == (25, 5)


@pytest.mark.asyncio
async def test_apply_generated_session_title_skips_user_named_sessions():
    session = _chat_session(title_source=ChatSessionTitleSource.USER)
    service = _FakeChatSessionService(session)
    client = _FakeModelClient([TextDelta(text="Ignored")])

    event, usage = await apply_generated_session_title(
        model_client=client,
        chat_session_service=service,
        session_id=SESSION_ID,
        user_id=USER_ID,
        user_message="How did sales do?",
        assistant_message="Sales grew 12%.",
    )

    assert event is None
    assert usage is None
    assert client.requests == []
    assert service.updated == []


@pytest.mark.asyncio
async def test_apply_generated_session_title_drops_title_renamed_mid_flight():
    seeded = _chat_session()
    renamed = _chat_session(title_source=ChatSessionTitleSource.USER).model_copy(
        update={"session_name": "My own name"}
    )
    responses = iter([seeded, renamed])

    class _RacingService(_FakeChatSessionService):
        async def get_session(self, session_id: str) -> ChatSessionModel | None:
            _ = session_id
            return next(responses)

    service = _RacingService(seeded)
    client = _FakeModelClient(
        [
            TextDelta(text="Generated title"),
            ModelUsage(input_tokens=20, output_tokens=4),
            ModelCompleted(stop_reason="stop"),
        ]
    )

    event, usage = await apply_generated_session_title(
        model_client=client,
        chat_session_service=service,
        session_id=SESSION_ID,
        user_id=USER_ID,
        user_message="How did sales do?",
        assistant_message="Sales grew 12%.",
    )

    assert event is None
    assert service.updated == []
    assert usage is not None


@pytest.mark.asyncio
async def test_apply_generated_session_title_keeps_usage_when_persist_fails():
    class _FailingUpdateService(_FakeChatSessionService):
        async def update_session(self, session_id, request, user_id):
            _ = (session_id, request, user_id)
            raise RuntimeError("database is locked")

    service = _FailingUpdateService(_chat_session())
    client = _FakeModelClient(
        [
            TextDelta(text="Sales Overview"),
            ModelUsage(input_tokens=25, output_tokens=5),
            ModelCompleted(stop_reason="stop"),
        ]
    )

    event, usage = await apply_generated_session_title(
        model_client=client,
        chat_session_service=service,
        session_id=SESSION_ID,
        user_id=USER_ID,
        user_message="How did sales do?",
        assistant_message="Sales grew 12%.",
    )

    assert event is None
    assert usage is not None
    assert (usage.input_tokens, usage.output_tokens) == (25, 5)


@pytest.mark.asyncio
async def test_stream_generates_title_and_folds_title_usage_into_session_totals():
    session = _chat_session()
    service = _FakeChatSessionService(session)
    model_client = _FakeModelClient(
        [
            TextDelta(text="Sales Overview"),
            ModelUsage(input_tokens=25, output_tokens=5),
            ModelCompleted(stop_reason="stop"),
        ]
    )
    agent = _FakeAgent(
        [
            SimpleRunEvent(
                event_type=RunEvent.CONTENTDELTA,
                content="Sales grew 12%.",
            ),
            SimpleRunEvent(
                event_type=RunEvent.RUNCOMPLETED,
                event_data=EventData(
                    root=RunUsageEventData(
                        usage=RunTokenUsage(
                            input_tokens=100,
                            output_tokens=20,
                            total_tokens=120,
                            cache_read_tokens=10,
                        )
                    )
                ),
            ),
        ],
        model_client,
    )

    events = [
        SimpleRunEvent.from_json(line)
        async for line in stream_agent_response(
            agent,  # type: ignore[arg-type]
            "How did sales do?",
            session_id=SESSION_ID,
            user_id=USER_ID,
            project_id=PROJECT_ID,
            chat_session_service=service,
        )
    ]

    assert [event.event_type for event in events] == [
        RunEvent.CONTENTDELTA,
        RunEvent.RUNCOMPLETED,
        RunEvent.SESSIONTITLECHANGED,
    ]
    assert events[1].event_data is not None
    completed_root = events[1].event_data.root
    assert isinstance(completed_root, RunUsageEventData)
    assert completed_root.session_usage is not None
    assert completed_root.session_usage.tokens_inbound == 100
    assert completed_root.session_usage.tokens_outbound == 20
    assert completed_root.session_usage.cache_read_tokens == 10
    assert completed_root.session_usage.last_turn_tokens_inbound == 100
    assert completed_root.session_usage.last_turn_tokens_outbound == 20
    assert completed_root.session_usage.last_turn_cache_read_tokens == 10
    assert completed_root.session_usage.context_tokens is None

    assert events[2].event_data is not None
    title_root = events[2].event_data.root
    assert isinstance(title_root, SessionTitleChangedEventData)
    assert title_root.session_usage is not None
    assert title_root.session_usage.tokens_inbound == 125
    assert title_root.session_usage.tokens_outbound == 25
    assert title_root.session_usage.cache_read_tokens == 10
    assert title_root.session_usage.last_turn_tokens_inbound == 100
    assert title_root.session_usage.last_turn_tokens_outbound == 20
    assert title_root.session_usage.context_tokens is None

    assert model_client.requests[0].messages[0].parts
    first_part = model_client.requests[0].messages[0].parts[0]
    assert isinstance(first_part, TextPart)
    assert "How did sales do?" in first_part.text
    assert service.session.session_name == "Sales Overview"
    assert service.session.title_source == ChatSessionTitleSource.AUTO
    # Title tokens count toward session totals but not latest-turn/context figures.
    assert service.session.tokens_inbound == 125
    assert service.session.tokens_outbound == 25
    assert service.session.cache_read_tokens == 10
    assert service.session.last_turn_tokens_inbound == 100
    assert service.session.last_turn_tokens_outbound == 20
    assert service.session.context_tokens is None


def _usage_event(
    event_type: RunEvent,
    usage: RunTokenUsage,
    *,
    agent_id: str | None = None,
    agent_name: str | None = None,
    parent_run_id: str | None = None,
) -> SimpleRunEvent:
    return SimpleRunEvent(
        event_type=event_type,
        event_data=EventData(
            root=RunUsageEventData(
                usage=usage,
                agent_id=agent_id,
                agent_name=agent_name,
                parent_run_id=parent_run_id,
            )
        ),
    )


@pytest.mark.asyncio
async def test_stream_emits_authoritative_session_usage_snapshots():
    session = _chat_session(title_source=ChatSessionTitleSource.USER).model_copy(
        update={
            "tokens_inbound": 100,
            "tokens_outbound": 40,
            "cache_read_tokens": 20,
            "last_turn_cache_read_tokens": 10,
        }
    )
    service = _FakeChatSessionService(session)
    model_client = _FakeModelClient([])
    member_attribution = {
        "agent_id": "member-sql",
        "agent_name": "SQL Agent",
        "parent_run_id": "coordinator-run-1",
    }
    agent = _FakeAgent(
        [
            _usage_event(
                RunEvent.RUNUSAGE,
                RunTokenUsage(input_tokens=10, output_tokens=3, cache_read_tokens=4),
            ),
            _usage_event(
                RunEvent.RUNUSAGE,
                RunTokenUsage(input_tokens=10, output_tokens=2, cache_read_tokens=5),
                **member_attribution,
            ),
            _usage_event(
                RunEvent.RUNUSAGE,
                RunTokenUsage(input_tokens=8, output_tokens=3, cache_read_tokens=2),
                **member_attribution,
            ),
            _usage_event(
                RunEvent.RUNUSAGE,
                RunTokenUsage(input_tokens=20, output_tokens=5, cache_read_tokens=6),
            ),
            _usage_event(
                RunEvent.RUNCOMPLETED,
                RunTokenUsage(input_tokens=18, output_tokens=5, total_tokens=23),
                **member_attribution,
            ),
            _usage_event(
                RunEvent.RUNCOMPLETED,
                RunTokenUsage(
                    input_tokens=30,
                    output_tokens=8,
                    total_tokens=38,
                    context_tokens=4200,
                ),
            ),
        ],
        model_client,
    )

    events = [
        SimpleRunEvent.from_json(line)
        async for line in stream_agent_response(
            agent,  # type: ignore[arg-type]
            "hello",
            session_id=SESSION_ID,
            project_id=PROJECT_ID,
            chat_session_service=service,
        )
    ]

    snapshots = []
    for event in events:
        if event.event_type not in (RunEvent.RUNUSAGE, RunEvent.RUNCOMPLETED):
            continue
        assert event.event_data is not None
        root = event.event_data.root
        assert isinstance(root, RunUsageEventData)
        assert root.session_usage is not None
        snapshots.append(root.session_usage)
    assert [(s.tokens_inbound, s.tokens_outbound, s.cache_read_tokens) for s in snapshots] == [
        (110, 43, 24),
        (120, 45, 29),
        (128, 48, 31),
        (148, 53, 37),
        (148, 53, 37),
        (148, 53, 37),
    ]
    final = snapshots[-1]
    assert final.last_turn_tokens_inbound == 30
    assert final.last_turn_tokens_outbound == 8
    assert final.last_turn_cache_read_tokens == 10
    assert final.context_tokens == 4200
    # The persisted session matches the final streamed snapshot.
    assert service.session.tokens_inbound == 148
    assert service.session.tokens_outbound == 53
    assert service.session.cache_read_tokens == 37
    assert service.session.last_turn_tokens_inbound == 30
    assert service.session.last_turn_tokens_outbound == 8
    assert service.session.last_turn_cache_read_tokens == 10
    assert service.session.context_tokens == 4200


@pytest.mark.asyncio
async def test_stream_skips_title_generation_when_run_pauses():
    session = _chat_session()
    service = _FakeChatSessionService(session)
    model_client = _FakeModelClient([TextDelta(text="Ignored")])
    agent = _FakeAgent(
        [
            SimpleRunEvent(event_type=RunEvent.CONTENTDELTA, content="Let me check."),
            SimpleRunEvent(event_type=RunEvent.RUNPAUSED),
        ],
        model_client,
    )

    events = [
        SimpleRunEvent.from_json(line)
        async for line in stream_agent_response(
            agent,  # type: ignore[arg-type]
            "Run python",
            session_id=SESSION_ID,
            user_id=USER_ID,
            project_id=PROJECT_ID,
            chat_session_service=service,
        )
    ]

    assert model_client.requests == []
    assert service.updated == []
    assert [event.event_type for event in events] == [
        RunEvent.CONTENTDELTA,
        RunEvent.RUNPAUSED,
    ]
