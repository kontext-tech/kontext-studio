from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from kontext.common.query.session_compatibility import is_session_compatible
from kontext.schema import QuerySessionModel, QuerySessionStatus


def _session(
    *,
    status: QuerySessionStatus = QuerySessionStatus.ACTIVE,
    catalog_revision: str | None = None,
) -> QuerySessionModel:
    return QuerySessionModel.model_construct(
        id=str(uuid4()),
        project_id=str(uuid4()),
        session_name="Session",
        status=status,
        catalog_revision=catalog_revision,
        created_at=datetime.now(UTC),
    )


def test_session_compatibility_allows_active_session() -> None:
    assert is_session_compatible(_session()) is True


def test_session_compatibility_rejects_inactive_session() -> None:
    assert is_session_compatible(_session(status=QuerySessionStatus.CLOSED)) is False


def test_session_compatibility_rejects_stale_catalog_revision() -> None:
    session = _session(catalog_revision="old-revision")

    assert is_session_compatible(session, expected_catalog_revision="new-revision") is False


def test_session_compatibility_accepts_matching_catalog_revision() -> None:
    session = _session(catalog_revision="same-revision")

    assert is_session_compatible(session, expected_catalog_revision="same-revision") is True
