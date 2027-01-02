"""
Tests for the chat handler module.
"""

import json
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from kontext.agentic.chat import workflow as chat_handler_module
from kontext.common.utils.datetime_utils import utc_now
from kontext.schema import (
    ArtifactAction,
    ArtifactType,
    ChatAttachmentContext,
    ChatAttachmentContextFile,
    ChatAttachmentContextTable,
    ChatRequest,
    ChatSessionArtifactModel,
    ChatSessionModel,
    EventData,
    FileFormatType,
    NotebookMutationResult,
    NotebookUpsertBlockAction,
    NotebookUpsertBlockActionPayload,
    PythonExecutionApprovalMode,
    RunEvent,
    RunTokenUsage,
    RunUsageEventData,
    SimpleRunEvent,
    ToolCall,
    ToolCallCompletedEventData,
    ToolCallResult,
)


class TestStreamAgentResponse:
    """Test cases for stream_agent_response method."""

    @pytest.fixture
    def chat_handler(self):
        """Chat handler module under test."""
        return chat_handler_module

    @pytest.fixture
    def mock_agent(self):
        """Mock agentic system."""

        class DummyAgent(SimpleNamespace):
            def bind_current_execution_run_id(self, current_execution_run_id: str | None) -> None:
                self.current_execution_run_id = current_execution_run_id

        return DummyAgent()

    @pytest.fixture
    def sample_events(self):
        """Sample neutral run events for testing."""
        return [
            SimpleRunEvent(event_type=RunEvent.CONTENTDELTA, content="Hello "),
            SimpleRunEvent(event_type=RunEvent.CONTENTDELTA, content="world!"),
            SimpleRunEvent(event_type=RunEvent.RUNCOMPLETED, content="Stream complete"),
        ]

    @pytest.mark.asyncio
    async def test_successful_streaming(self, chat_handler, mock_agent, sample_events):
        """Test successful streaming of agent responses."""

        async def mock_stream_response(*args, **kwargs):
            for event in sample_events:
                # Agentic systems yield neutral SimpleRunEvent objects.
                yield event
            yield SimpleRunEvent(event_type=RunEvent.RUNCOMPLETED, content="Done")

        mock_agent.stream_response = mock_stream_response

        events = []
        async for event_json in chat_handler.stream_agent_response(mock_agent, "Hello"):
            event_data = json.loads(event_json.strip())
            events.append(event_data)

        # Should have content events and completion event
        assert len(events) >= 2
        assert any(e.get("eventType") == "content_delta" for e in events)
        assert any(e.get("eventType") == "run_completed" for e in events)

    @pytest.mark.asyncio
    async def test_streaming_with_session_and_user(self, chat_handler, mock_agent):
        """Test streaming with session_id and user_id."""

        async def mock_stream_response(message, session_id=None, user_id=None, **kwargs):
            assert session_id is not None
            assert user_id is not None
            yield SimpleRunEvent(event_type=RunEvent.RUNCOMPLETED, content="Done")

        mock_agent.stream_response = mock_stream_response

        session_id = str(uuid.uuid4())
        user_id = str(uuid.uuid4())

        events = []
        async for event_json in chat_handler.stream_agent_response(
            mock_agent, "Hello", session_id=session_id, user_id=user_id
        ):
            events.append(json.loads(event_json.strip()))

        assert len(events) > 0

    @pytest.mark.asyncio
    async def test_agent_error_handling(self, chat_handler, mock_agent):
        """Test error handling in agent streaming."""

        async def mock_stream_response(*args, **kwargs):
            yield SimpleRunEvent(event_type=RunEvent.RUNERROR, error_details="Agent failed")

        mock_agent.stream_response = mock_stream_response

        events = []
        async for event_json in chat_handler.stream_agent_response(mock_agent, "Hello"):
            events.append(json.loads(event_json.strip()))

        # Should have error event
        assert len(events) > 0
        assert any(e.get("eventType") == "run_error" for e in events)

    @pytest.mark.asyncio
    async def test_emits_artifact_event_immediately_after_tool_completion(
        self, chat_handler, mock_agent
    ):
        session_id = str(uuid.uuid4())
        artifact_id = str(uuid.uuid4())

        async def mock_stream_response(*args, **kwargs):
            _ = args, kwargs
            yield SimpleRunEvent(
                event_type=RunEvent.TOOLCALLCOMPLETED,
                event_data=EventData(
                    root=ToolCallCompletedEventData(
                        tool=ToolCall(
                            tool_call_id="tool-1",
                            tool_name="create_notebook",
                            result=ToolCallResult(
                                root=NotebookMutationResult(
                                    success=True,
                                    message="created",
                                    notebook_id=artifact_id,
                                    actions=[
                                        ArtifactAction(
                                            root=NotebookUpsertBlockAction(
                                                sequence=1,
                                                action_type="upsertBlock",
                                                payload=NotebookUpsertBlockActionPayload(
                                                    cid="block-1",
                                                    block_type="paragraph",
                                                    data={"content": "hi"},
                                                ),
                                            )
                                        )
                                    ],
                                )
                            ),
                        )
                    )
                ),
            )
            yield SimpleRunEvent(event_type=RunEvent.RUNCOMPLETED, content="Done")

        class _ChatSessionService:
            async def list_artifacts(self, requested_session_id: str):
                timestamp = datetime(2026, 5, 8, tzinfo=UTC)
                assert requested_session_id == session_id
                return [
                    ChatSessionArtifactModel(
                        id=str(uuid.uuid4()),
                        session_id=session_id,
                        artifact_id=artifact_id,
                        artifact_type=ArtifactType.NOTEBOOK,
                        title="Notebook",
                        created_at=timestamp,
                        updated_at=timestamp,
                    )
                ]

            async def record_token_usage_delta(self, *args, **kwargs):
                _ = args, kwargs
                return None

            async def update_token_usage(self, *args, **kwargs):
                _ = args, kwargs
                return None

        mock_agent.stream_response = mock_stream_response

        events = []
        async for event_json in chat_handler.stream_agent_response(
            mock_agent,
            "Hello",
            session_id=session_id,
            project_id=str(uuid.uuid4()),
            chat_session_service=_ChatSessionService(),
        ):
            events.append(json.loads(event_json.strip()))

        assert [event["eventType"] for event in events] == [
            "tool_call_completed",
            "artifact_changed",
            "run_completed",
        ]
        assert events[1]["eventData"]["artifact"]["artifactId"] == artifact_id

    @pytest.mark.asyncio
    async def test_records_latest_turn_and_context_usage(self, chat_handler, mock_agent):
        """The completed event's usage feeds latest-turn and context fields on the session."""
        session_id = str(uuid.uuid4())
        project_id = str(uuid.uuid4())
        recorded: dict[str, object] = {}

        async def mock_stream_response(*args, **kwargs):
            yield SimpleRunEvent(
                event_type=RunEvent.RUNCOMPLETED,
                event_data=EventData(
                    root=RunUsageEventData(
                        agent_id="sql-agent",
                        agent_name="SQL Agent",
                        parent_run_id="root-run",
                        usage=RunTokenUsage(
                            input_tokens=100,
                            output_tokens=20,
                            total_tokens=120,
                            cache_read_tokens=10,
                            context_tokens=6000,
                        ),
                    )
                ),
            )
            yield SimpleRunEvent(
                event_type=RunEvent.RUNCOMPLETED,
                event_data=EventData(
                    root=RunUsageEventData(
                        usage=RunTokenUsage(
                            input_tokens=250,
                            output_tokens=60,
                            total_tokens=310,
                            cache_read_tokens=40,
                            context_tokens=4200,
                        ),
                    )
                ),
            )

        mock_agent.stream_response = mock_stream_response

        class _ChatSessionService:
            async def get_session(self, session_id):
                _ = session_id
                return SimpleNamespace(
                    tokens_inbound=1000,
                    tokens_outbound=300,
                    cache_read_tokens=120,
                    model_selection_id=None,
                )

            async def record_token_usage_delta(self, *args, **kwargs):
                _ = args, kwargs
                return None

            async def update_token_usage(self, *args, **kwargs):
                _ = args
                recorded.update(kwargs)

        events = []
        async for event_json in chat_handler.stream_agent_response(
            mock_agent,
            "Hello",
            session_id=session_id,
            project_id=project_id,
            chat_session_service=_ChatSessionService(),
        ):
            events.append(json.loads(event_json.strip()))

        assert recorded["session_id"] == session_id
        assert recorded["tokens_inbound"] == 1350
        assert recorded["tokens_outbound"] == 380
        # Session totals span every agent; last-turn and context figures stay
        # scoped to the coordinator's root run.
        assert recorded["context_tokens"] == 4200
        assert recorded["last_turn_tokens_inbound"] == 250
        assert recorded["last_turn_tokens_outbound"] == 60
        assert recorded["cache_read_tokens"] == 170
        assert recorded["last_turn_cache_read_tokens"] == 40

    @pytest.mark.asyncio
    async def test_records_call_usage_when_run_ends_in_error(self, chat_handler, mock_agent):
        session_id = str(uuid.uuid4())
        project_id = str(uuid.uuid4())
        recorded: dict[str, object] = {}

        async def mock_stream_response(*args, **kwargs):
            yield SimpleRunEvent(
                event_type=RunEvent.RUNUSAGE,
                event_data=EventData(
                    root=RunUsageEventData(
                        usage=RunTokenUsage(
                            input_tokens=100,
                            output_tokens=20,
                            total_tokens=120,
                            cache_read_tokens=5,
                        )
                    )
                ),
            )
            yield SimpleRunEvent(event_type=RunEvent.RUNERROR, error_details="boom")

        mock_agent.stream_response = mock_stream_response

        class _ChatSessionService:
            async def get_session(self, session_id):
                _ = session_id
                return SimpleNamespace(
                    tokens_inbound=0,
                    tokens_outbound=0,
                    cache_read_tokens=0,
                    model_selection_id=None,
                )

            async def record_token_usage_delta(self, *args, **kwargs):
                _ = args, kwargs
                return None

            async def update_token_usage(self, *args, **kwargs):
                _ = args
                recorded.update(kwargs)

        events = []
        async for event_json in chat_handler.stream_agent_response(
            mock_agent,
            "Hello",
            session_id=session_id,
            project_id=project_id,
            chat_session_service=_ChatSessionService(),
        ):
            events.append(json.loads(event_json.strip()))

        assert recorded["tokens_inbound"] == 100
        assert recorded["tokens_outbound"] == 20
        assert recorded["last_turn_tokens_inbound"] == 100
        assert recorded["last_turn_tokens_outbound"] == 20
        assert recorded["context_tokens"] == 120
        assert recorded["cache_read_tokens"] == 5
        assert any(event.get("eventType") == "run_error" for event in events)

    @pytest.mark.asyncio
    async def test_records_mixed_completed_and_failed_call_usage(self, chat_handler, mock_agent):
        session_id = str(uuid.uuid4())
        project_id = str(uuid.uuid4())
        recorded: dict[str, object] = {}

        async def mock_stream_response(*args, **kwargs):
            yield SimpleRunEvent(
                event_type=RunEvent.RUNUSAGE,
                event_data=EventData(
                    root=RunUsageEventData(
                        usage=RunTokenUsage(
                            input_tokens=100,
                            output_tokens=20,
                            total_tokens=120,
                            cache_read_tokens=5,
                        )
                    )
                ),
            )
            yield SimpleRunEvent(
                event_type=RunEvent.RUNCOMPLETED,
                event_data=EventData(
                    root=RunUsageEventData(
                        agent_id="notebook",
                        parent_run_id="root-run",
                        usage=RunTokenUsage(
                            input_tokens=500,
                            output_tokens=100,
                            total_tokens=600,
                            cache_read_tokens=10,
                        ),
                    )
                ),
            )
            yield SimpleRunEvent(event_type=RunEvent.RUNERROR, error_details="boom")

        mock_agent.stream_response = mock_stream_response

        class _ChatSessionService:
            async def get_session(self, session_id):
                _ = session_id
                return SimpleNamespace(
                    tokens_inbound=0,
                    tokens_outbound=0,
                    cache_read_tokens=0,
                    model_selection_id=None,
                )

            async def record_token_usage_delta(self, *args, **kwargs):
                _ = args, kwargs
                return None

            async def update_token_usage(self, *args, **kwargs):
                _ = args
                recorded.update(kwargs)

        async for _ in chat_handler.stream_agent_response(
            mock_agent,
            "Hello",
            session_id=session_id,
            project_id=project_id,
            chat_session_service=_ChatSessionService(),
        ):
            pass

        assert recorded["tokens_inbound"] == 600
        assert recorded["tokens_outbound"] == 120
        assert recorded["cache_read_tokens"] == 15
        assert recorded["last_turn_tokens_inbound"] == 100
        assert recorded["last_turn_tokens_outbound"] == 20
        assert recorded["last_turn_cache_read_tokens"] == 5
        assert recorded["context_tokens"] == 120


class TestCreateAgent:
    """Test cases for create_agent method."""

    @pytest.fixture
    def chat_handler(self):
        """Chat handler module under test."""
        return chat_handler_module

    @pytest.fixture
    def chat_request(self):
        """Valid ChatRequest for testing."""
        return ChatRequest(
            project_id=str(uuid.uuid4()),
            session_id=str(uuid.uuid4()),
            message="Hello AI!",
        )

    @pytest.fixture
    def mock_provider(self):
        """Mock service provider."""
        return MagicMock()

    @pytest.mark.asyncio
    async def test_creates_agent_with_correct_params(
        self, chat_handler, chat_request, mock_provider
    ):
        """Test that agent is created with correct parameters."""
        user_id = str(uuid.uuid4())
        mock_project = MagicMock()

        with (
            patch("kontext.agentic.chat.context.AgentConfigBuilder") as mock_config_builder,
            patch("kontext.agentic.chat.workflow.create_agentic_system") as mock_create_agent,
        ):
            mock_config = MagicMock()
            mock_config_builder.from_runtime_provider.return_value = mock_config
            mock_agent = MagicMock()
            mock_create_agent.return_value = mock_agent

            result = await chat_handler.create_agent(
                chat_request, mock_provider, mock_project, user_id=user_id
            )

            assert result == mock_agent
            mock_create_agent.assert_called_once()
            _kwargs = mock_create_agent.call_args.kwargs
            context = _kwargs["context"]
            assert context.config == mock_config
            assert context.project == mock_project
            assert not hasattr(context, "project_id")
            assert context.runtime_provider == mock_provider
            assert context.session_id == str(chat_request.session_id)
            assert context.user_id == user_id
            assert not hasattr(context, "model_id")
            assert context.query_session_id is None
            assert context.catalog_connection_id is None
            assert context.default_namespace is None
            assert context.default_entity_id is None
            assert context.engine_type is None

    @pytest.mark.asyncio
    async def test_creates_agent_with_attached_data_context(
        self, chat_handler, chat_request, mock_provider
    ):
        user_id = str(uuid.uuid4())
        project_id = str(uuid.uuid4())
        mock_project = MagicMock()
        mock_project.id = project_id
        session = ChatSessionModel(
            id=str(chat_request.session_id),
            project_id=str(chat_request.project_id),
            session_name="Attached files chat",
            date_created=utc_now(),
            python_execution_approval_mode=PythonExecutionApprovalMode.ALWAYSASK,
            is_deleted=False,
        )
        file_id = str(uuid.uuid4())
        attachment_context = ChatAttachmentContext(
            upload_preparation_run_id=str(uuid.uuid4()),
            internal_catalog_connection_id=str(uuid.uuid4()),
            files=[
                ChatAttachmentContextFile(
                    file_id=file_id,
                    file_name="Financial Sample.xlsx",
                    file_type=FileFormatType.EXCEL,
                )
            ],
            tables=[
                ChatAttachmentContextTable(
                    file_id=file_id,
                    entity_id=str(uuid.uuid4()),
                    namespace_name="bronze",
                    entity_name="Financial_Sample_Sheet1",
                    row_count=700,
                    column_names=["Segment", "Country", "Product"],
                )
            ],
        )

        mock_provider.get_chat_session_service.return_value.get_attachment_context = AsyncMock(
            return_value=attachment_context
        )

        with (
            patch("kontext.agentic.chat.context.AgentConfigBuilder") as mock_config_builder,
            patch("kontext.agentic.chat.workflow.create_agentic_system") as mock_create_agent,
        ):
            mock_config = MagicMock()
            mock_config_builder.from_runtime_provider.return_value = mock_config
            mock_agent = MagicMock()
            mock_create_agent.return_value = mock_agent

            result = await chat_handler.create_agent(
                chat_request,
                mock_provider,
                mock_project,
                user_id=user_id,
                session=session,
            )

            assert result == mock_agent
            context = mock_create_agent.call_args.kwargs["context"]
            assert context.attached_data_sources is not None
            assert len(context.attached_data_sources) == 1
            assert context.attached_data_sources[0].file_name == "Financial Sample.xlsx"
            assert context.attached_data_summary is not None
            assert "Financial Sample.xlsx" in context.attached_data_summary
            assert "bronze.Financial_Sample_Sheet1" in context.attached_data_summary
