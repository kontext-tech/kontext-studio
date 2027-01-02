"""Hydrate a chat session's working tables for the DuckDB query session.

Working tables are the chat session's ``DATATABLE`` artifacts plus the
unpublished result tables tracked in the agent's shared session state. They are
exposed to agent SQL as ``workspace.main.<name>`` for the duration of one
execution and never persisted into the (reusable) query session, so chats
sharing a session cannot see each other's tables.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from kontext.common.query.engine import WorkingTable
from kontext.schema import ArtifactType

if TYPE_CHECKING:
    from kontext.common.protocols import ChatSessionServiceProtocol, FileServiceProtocol


def working_table_name(artifact_id: str) -> str:
    """Return the SQL-safe working table name for a data-table artifact id."""
    compact = str(artifact_id).replace("-", "").lower()
    return f"dt_{compact[:12]}"


async def load_chat_working_tables(
    *,
    project_id: str,
    chat_session_id: str | None,
    chat_session_service: ChatSessionServiceProtocol | None,
    file_service: FileServiceProtocol | None,
    working_table_ids: Sequence[str] | None = None,
) -> tuple[WorkingTable, ...]:
    """Load the chat's working tables as engine working tables.

    Explicit ``working_table_ids`` (for example the agent's shared-session
    descriptors, which include unpublished SQL working tables) are combined
    with the chat session's linked ``DATATABLE`` artifacts.
    """
    if file_service is None:
        return ()

    artifact_ids: list[str] = []
    seen: set[str] = set()
    for artifact_id in working_table_ids or ():
        normalized = str(artifact_id)
        if normalized and normalized not in seen:
            seen.add(normalized)
            artifact_ids.append(normalized)

    if chat_session_id and chat_session_service is not None:
        try:
            artifacts = await chat_session_service.list_artifacts(str(chat_session_id))
        except Exception:
            artifacts = []
        for artifact in artifacts:
            artifact_id = str(artifact.artifact_id) if artifact.artifact_id else ""
            if (
                artifact.artifact_type == ArtifactType.DATATABLE
                and artifact_id
                and artifact_id not in seen
            ):
                seen.add(artifact_id)
                artifact_ids.append(artifact_id)

    tables: list[WorkingTable] = []
    for artifact_id in artifact_ids:
        try:
            inline = await file_service.get_inline_data_rows(
                project_id, artifact_id, offset=0, limit=None
            )
        except Exception:
            continue
        table = inline.table
        if table is None or not table.columns:
            continue
        rows: list[list[Any]] = [list(row) for row in (table.rows or [])]
        tables.append(
            WorkingTable(
                name=working_table_name(artifact_id),
                columns=list(table.columns),
                rows=rows,
            )
        )
    return tuple(tables)
