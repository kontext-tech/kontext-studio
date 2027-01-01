from __future__ import annotations

from contextlib import contextmanager
from uuid import UUID, uuid4

from kontext.data.chat_session_service import (
    ChatSessionDataService,
    _attachment_context_to_response,
    _chat_session_to_response,
)
from kontext.data.models import ChatSession, ChatSessionArtifact, ChatSessionAttachmentContext
from kontext.schema import (
    ArtifactType,
    ChatAttachmentContext,
    ChatAttachmentContextFile,
    ChatAttachmentContextTable,
    ChatSessionTitleSource,
    CreateChatSessionRequest,
    FileFormatType,
    PythonExecutionApprovalMode,
    UpdateChatSessionRequest,
)


def test_get_session_resolved_model_config_coerces_string_session_id_to_uuid():
    service = ChatSessionDataService("c1658a20-3558-4f89-b719-9573ef5e271b")
    captured = {}

    class FakeResult:
        def scalar_one_or_none(self):
            return {"provider_model_name": "test-model"}

    class FakeSession:
        def execute(self, stmt):
            captured["stmt"] = stmt
            return FakeResult()

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        yield FakeSession()

    service._session_scope = fake_session_scope  # type: ignore[method-assign]

    result = service._get_session_resolved_model_config_sync("c5dcdeff-aba0-43e0-95a4-b60074a01381")

    assert result == {"provider_model_name": "test-model"}

    criteria = list(captured["stmt"]._where_criteria)
    session_id_clause = next(
        criterion for criterion in criteria if getattr(criterion.left, "name", None) == "id"
    )
    project_id_clause = next(
        criterion for criterion in criteria if getattr(criterion.left, "name", None) == "project_id"
    )

    assert isinstance(session_id_clause.right.value, UUID)
    assert isinstance(project_id_clause.right.value, UUID)


def test_chat_session_to_response_includes_python_execution_approval_mode():
    session = ChatSession(
        id="c5dcdeff-aba0-43e0-95a4-b60074a01381",
        project_id="c1658a20-3558-4f89-b719-9573ef5e271b",
        session_name="Session",
        python_execution_approval_mode="auto_approve",
        is_deleted=False,
    )

    model = _chat_session_to_response(session)

    assert model.python_execution_approval_mode == PythonExecutionApprovalMode.AUTOAPPROVE


def test_chat_session_to_response_includes_context_and_latest_turn_usage():
    session = ChatSession(
        id="c5dcdeff-aba0-43e0-95a4-b60074a01381",
        project_id="c1658a20-3558-4f89-b719-9573ef5e271b",
        session_name="Session",
        tokens_inbound=1200,
        tokens_outbound=300,
        cache_read_tokens=450,
        context_tokens=900,
        last_turn_tokens_inbound=250,
        last_turn_tokens_outbound=60,
        is_deleted=False,
    )

    model = _chat_session_to_response(session)

    assert model.cache_read_tokens == 450
    assert model.context_tokens == 900
    assert model.last_turn_tokens_inbound == 250
    assert model.last_turn_tokens_outbound == 60


def test_update_token_usage_persists_latest_turn_and_context_fields():
    session_id = "c5dcdeff-aba0-43e0-95a4-b60074a01381"
    service = ChatSessionDataService("c1658a20-3558-4f89-b719-9573ef5e271b")
    session = ChatSession(
        id=session_id,
        project_id="c1658a20-3558-4f89-b719-9573ef5e271b",
        session_name="Session",
        is_deleted=False,
        tokens_inbound=10,
        tokens_outbound=5,
        cache_read_tokens=3,
        context_tokens=50,
        last_turn_tokens_inbound=4,
        last_turn_tokens_outbound=2,
        last_turn_cache_read_tokens=1,
    )

    class FakeResult:
        def scalar_one_or_none(self):
            return session

    class FakeSession:
        def execute(self, stmt):
            return FakeResult()

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        yield FakeSession()

    service._session_scope = fake_session_scope  # type: ignore[method-assign]

    service.update_token_usage(
        session_id=session_id,
        tokens_inbound=100,
        tokens_outbound=40,
        cache_read_tokens=35,
        context_tokens=900,
        last_turn_tokens_inbound=25,
        last_turn_tokens_outbound=7,
        last_turn_cache_read_tokens=12,
    )

    assert (session.tokens_inbound, session.tokens_outbound) == (100, 40)
    assert session.cache_read_tokens == 35
    assert session.context_tokens == 900
    assert (session.last_turn_tokens_inbound, session.last_turn_tokens_outbound) == (25, 7)
    assert session.last_turn_cache_read_tokens == 12

    # Omitted detail fields leave the stored snapshot untouched.
    service.update_token_usage(session_id=session_id, tokens_inbound=110, tokens_outbound=45)

    assert session.cache_read_tokens == 35
    assert session.context_tokens == 900
    assert (session.last_turn_tokens_inbound, session.last_turn_tokens_outbound) == (25, 7)
    assert session.last_turn_cache_read_tokens == 12


def test_create_session_infers_engine_type_from_catalog_connection():
    project_id = "c1658a20-3558-4f89-b719-9573ef5e271b"
    connection_id = "c5dcdeff-aba0-43e0-95a4-b60074a01381"
    service = ChatSessionDataService(project_id)

    class FakeResult:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class FakeSession:
        def __init__(self):
            self.created = None

        def execute(self, stmt):
            if "catalog_connections" in str(stmt):
                return FakeResult("postgresql_external")
            return FakeResult(None)

        def add(self, entity):
            if entity.id is None:
                entity.id = uuid4()
            self.created = entity

        def flush(self):
            return None

        def expunge(self, _entity):
            return None

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        _ = commit
        yield FakeSession()

    service._session_scope = fake_session_scope  # type: ignore[method-assign]

    session = service._create_session_sync(
        CreateChatSessionRequest(
            project_id=project_id,
            session_name="PostgreSQL chat",
            default_catalog_connection_id=connection_id,
        ),
        user_id=None,
    )

    assert session.engine_type == "DuckDB"
    assert session.title_source == ChatSessionTitleSource.SEED


def test_update_session_records_title_source_for_renames():
    project_id = "c1658a20-3558-4f89-b719-9573ef5e271b"
    chat_session_id = "c5dcdeff-aba0-43e0-95a4-b60074a01381"
    service = ChatSessionDataService(project_id)
    persisted = ChatSession(
        id=UUID(chat_session_id),
        project_id=UUID(project_id),
        session_name="Seed title",
        title_source="seed",
        is_deleted=False,
    )

    class FakeResult:
        def scalar_one_or_none(self):
            return persisted

    class FakeSession:
        def execute(self, _stmt):
            return FakeResult()

        def flush(self):
            return None

        def expunge(self, _entity):
            return None

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        _ = commit
        yield FakeSession()

    service._session_scope = fake_session_scope  # type: ignore[method-assign]

    renamed = service._update_session_sync(
        chat_session_id,
        UpdateChatSessionRequest(session_name="My analysis"),
        user_id=None,
    )
    assert renamed.title_source == ChatSessionTitleSource.USER

    persisted.title_source = "seed"
    auto_titled = service._update_session_sync(
        chat_session_id,
        UpdateChatSessionRequest(
            session_name="Sales overview",
            title_source=ChatSessionTitleSource.AUTO,
        ),
        user_id=None,
    )
    assert auto_titled.title_source == ChatSessionTitleSource.AUTO

    persisted.title_source = "user"
    untouched = service._update_session_sync(
        chat_session_id,
        UpdateChatSessionRequest(default_namespace="finance"),
        user_id=None,
    )
    assert untouched.title_source == ChatSessionTitleSource.USER


def test_update_session_infers_engine_type_when_connection_changes():
    project_id = "c1658a20-3558-4f89-b719-9573ef5e271b"
    chat_session_id = "c5dcdeff-aba0-43e0-95a4-b60074a01381"
    connection_id = "8b86be1f-31d9-4d5f-9cd9-b174542fab6d"
    service = ChatSessionDataService(project_id)
    persisted = ChatSession(
        id=UUID(chat_session_id),
        project_id=UUID(project_id),
        session_name="Existing",
        engine_type="DuckDB",
        is_deleted=False,
    )

    class FakeResult:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class FakeSession:
        def execute(self, stmt):
            if "catalog_connections" in str(stmt):
                return FakeResult("mysql_external")
            return FakeResult(persisted)

        def flush(self):
            return None

        def expunge(self, _entity):
            return None

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        _ = commit
        yield FakeSession()

    service._session_scope = fake_session_scope  # type: ignore[method-assign]

    updated = service._update_session_sync(
        chat_session_id,
        UpdateChatSessionRequest(default_catalog_connection_id=connection_id),
        user_id=None,
    )

    assert updated.engine_type == "DuckDB"


def _artifact_upsert_service(existing: ChatSessionArtifact):
    service = ChatSessionDataService("c1658a20-3558-4f89-b719-9573ef5e271b")

    class FakeResult:
        def scalar_one_or_none(self):
            return existing

    class FakeSession:
        def execute(self, _stmt):
            return FakeResult()

        def add(self, entity):
            raise AssertionError("should not add a new artifact when one exists")

        def flush(self):
            return None

        def expunge(self, _entity):
            return None

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        _ = commit
        yield FakeSession()

    service._session_scope = fake_session_scope  # type: ignore[method-assign]
    return service


def test_upsert_artifact_preserves_existing_title_and_meta_when_none():
    session_id = uuid4()
    artifact_id = uuid4()
    existing = ChatSessionArtifact(
        id=uuid4(),
        session_id=session_id,
        artifact_id=artifact_id,
        artifact_type=ArtifactType.DATATABLE.value,
        title="Transactions by type",
        meta={"sql": "SELECT 1"},
    )
    service = _artifact_upsert_service(existing)

    updated = service.upsert_artifact_sync(
        session_id=session_id,
        artifact_id=artifact_id,
        artifact_type=ArtifactType.DATATABLE.value,
        title=None,
        meta=None,
    )

    assert updated.title == "Transactions by type"
    assert updated.meta == {"sql": "SELECT 1"}


def test_upsert_artifact_overwrites_title_and_meta_when_provided():
    session_id = uuid4()
    artifact_id = uuid4()
    existing = ChatSessionArtifact(
        id=uuid4(),
        session_id=session_id,
        artifact_id=artifact_id,
        artifact_type=ArtifactType.DATATABLE.value,
        title="old",
        meta={"sql": "SELECT old"},
    )
    service = _artifact_upsert_service(existing)

    updated = service.upsert_artifact_sync(
        session_id=session_id,
        artifact_id=artifact_id,
        artifact_type=ArtifactType.DATATABLE.value,
        title="new",
        meta={"sql": "SELECT new"},
    )

    assert updated.title == "new"
    assert updated.meta == {"sql": "SELECT new"}


def test_attachment_context_round_trips_through_data_service():
    project_id = "c1658a20-3558-4f89-b719-9573ef5e271b"
    chat_session_id = "c5dcdeff-aba0-43e0-95a4-b60074a01381"
    service = ChatSessionDataService(project_id)
    persisted_by_id: dict[UUID, ChatSessionAttachmentContext] = {}

    class FakeSession:
        def get(self, model, key):
            if model is ChatSessionAttachmentContext:
                return persisted_by_id.get(key)
            return None

        def add(self, entity):
            persisted_by_id[entity.chat_session_id] = entity

        def flush(self):
            return None

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        _ = commit
        yield FakeSession()

    service._session_scope = fake_session_scope  # type: ignore[method-assign]

    context = ChatAttachmentContext(
        upload_preparation_run_id="8b86be1f-31d9-4d5f-9cd9-b174542fab6d",
        internal_catalog_connection_id="ca723b78-0874-44c7-b15f-47a57b31bebb",
        files=[
            ChatAttachmentContextFile(
                file_id="8d7b4a5b-c7eb-44af-91da-7d80fca792e7",
                file_name="Financial Sample.xlsx",
                file_type=FileFormatType.EXCEL,
            )
        ],
        tables=[
            ChatAttachmentContextTable(
                file_id="8d7b4a5b-c7eb-44af-91da-7d80fca792e7",
                entity_id="6bb19f25-411f-469a-b953-b3992e8b1f8c",
                namespace_name="bronze",
                entity_name="Financial_Sample_Sheet1",
                row_count=700,
                column_names=["Segment", "Country", "Product"],
            )
        ],
    )

    saved = service._upsert_attachment_context_sync(chat_session_id, context)
    loaded = service._get_attachment_context_sync(chat_session_id)

    assert saved == context
    assert loaded == context
    record = persisted_by_id[UUID(chat_session_id)]
    assert _attachment_context_to_response(record) == context


def test_delete_session_soft_deletes_session_workspace_files():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from kontext.data.base_service import ensure_uuid
    from kontext.data.database import Base
    from kontext.data.models import ProjectFile

    project_id = ensure_uuid("c1658a20-3558-4f89-b719-9573ef5e271b")
    chat_session_id = ensure_uuid("c5dcdeff-aba0-43e0-95a4-b60074a01381")
    other_session_id = ensure_uuid("f5dcdeff-aba0-43e0-95a4-b60074a01382")
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {"project": None}},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    with session_factory() as session:
        session.add(
            ChatSession(
                id=chat_session_id,
                project_id=project_id,
                session_name="Session",
                is_deleted=False,
            )
        )
        for name, prefix in (
            ("working.dt", f".workspace/{chat_session_id}"),
            ("other.dt", f".workspace/{other_session_id}"),
            ("project.dt", ".dts"),
        ):
            session.add(
                ProjectFile(
                    id=uuid4(),
                    name=name,
                    prefix=prefix,
                    file_type=FileFormatType.DATATABLE.value,
                    size=1,
                    project_id=project_id,
                    is_deleted=False,
                )
            )
        session.commit()

    service = ChatSessionDataService(str(project_id))

    @contextmanager
    def session_scope(*, commit: bool = True):
        session = session_factory()
        try:
            yield session
            if commit:
                session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    service._session_scope = session_scope  # type: ignore[method-assign]

    service._delete_session_sync(chat_session_id, user_id=None)

    with session_factory() as session:
        files = {file.name: file for file in session.query(ProjectFile).all()}
        deleted_session = session.get(ChatSession, chat_session_id)

    assert deleted_session is not None
    assert deleted_session.is_deleted is True
    assert files["working.dt"].is_deleted is True
    assert files["working.dt"].date_deleted is not None
    assert files["other.dt"].is_deleted is False
    assert files["project.dt"].is_deleted is False
