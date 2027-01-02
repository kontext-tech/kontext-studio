"""Shared query-session compatibility helpers.

These are pure predicates over the generated ``QuerySessionModel`` contract, so
they live in ``kontext-common`` and are usable by the query orchestration layer,
the in-process execution adapter, and the Python client without any of them
depending on each other.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from kontext.common.utils.enum_utils import enum_value
from kontext.schema import QueryEngineType, QuerySessionModel, QuerySessionStatus


def normalize_engine_value(engine_type: QueryEngineType | str | None) -> str | None:
    """Normalize enum and string engine values for comparisons."""
    value = enum_value(engine_type)
    return value.lower() if value is not None else None


def parse_query_engine_type(engine_type: QueryEngineType | str | None) -> QueryEngineType | None:
    """Return a validated QueryEngineType for supported values, else ``None``."""
    normalized = normalize_engine_value(engine_type)
    if normalized is None:
        return None
    for candidate in QueryEngineType:
        if normalize_engine_value(candidate) == normalized:
            return candidate
    return None


def get_session_timestamp(session: QuerySessionModel) -> float:
    """Get the best available timestamp for session preference ordering."""
    for value in (
        session.last_accessed_at,
        session.updated_at,
        session.created_at,
    ):
        if not value:
            continue
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
    return 0.0


def is_session_compatible(
    session: QuerySessionModel,
    *,
    expected_session_id: UUID | str | None = None,
    expected_catalog_revision: str | None = None,
) -> bool:
    """Return whether an existing session is safe to reuse.

    Sessions are single-scope ("all federated data sources"); reuse only
    depends on lifecycle status and the composite catalog revision the session
    materialized.
    """
    if session.status not in (
        QuerySessionStatus.ACTIVE,
        QuerySessionStatus.INITIALIZING,
    ):
        return False

    if expected_session_id and str(session.id) != str(expected_session_id):
        return False

    # A session materializes the catalogs at initialization time. If any
    # attached catalog changed since then, reject reuse so a fresh session is
    # built from the current data.
    return not (
        expected_catalog_revision
        and getattr(session, "catalog_revision", None)
        and session.catalog_revision != expected_catalog_revision
    )


def sort_sessions_by_preference(
    sessions: list[QuerySessionModel],
) -> list[QuerySessionModel]:
    """Prefer active sessions, then the most recently touched ones."""
    return sorted(
        sessions,
        key=lambda session: (
            0 if session.status == QuerySessionStatus.ACTIVE else 1,
            -get_session_timestamp(session),
        ),
    )
