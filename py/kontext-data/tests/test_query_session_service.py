from __future__ import annotations

from contextlib import contextmanager
from uuid import UUID

from kontext.data.query_session_service import QuerySessionDataService
from kontext.schema import CreateQuerySessionRequest, QuerySessionStatus


def test_create_session_starts_initializing_without_query_scope_fields() -> None:
    project_id = "c1658a20-3558-4f89-b719-9573ef5e271b"
    service = QuerySessionDataService(project_id)

    class FakeSession:
        def __init__(self):
            self.created = None

        def add(self, entity):
            self.created = entity

        def flush(self):
            return None

        def refresh(self, _entity):
            return None

        def expunge(self, _entity):
            return None

    fake_session = FakeSession()

    @contextmanager
    def fake_session_scope(*, commit: bool = True):
        _ = commit
        yield fake_session

    service._session_scope = fake_session_scope  # type: ignore[method-assign]

    session = service.create_session(
        CreateQuerySessionRequest(
            project_id=project_id,
            session_name="New session",
        ),
        user_id=None,
    )

    assert session.status == QuerySessionStatus.INITIALIZING
    assert fake_session.created is not None
    assert fake_session.created.project_id == UUID(project_id)
