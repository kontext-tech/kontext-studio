"""Tests for chat working-table hydration into the DuckDB query session."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from kontext.jobs.working_table_hydration import (
    load_chat_working_tables,
    working_table_name,
)
from kontext.schema import ArtifactType, DataColumn, DataTable, InlineData


def test_working_table_name_is_short_and_deterministic() -> None:
    artifact_id = "8b9e2545-1e90-49ec-a1a1-dd19515ad3ca"

    assert working_table_name(artifact_id) == "dt_8b9e25451e90"
    assert working_table_name(artifact_id) == working_table_name(artifact_id)


@pytest.mark.asyncio
async def test_load_combines_explicit_ids_and_chat_artifacts_without_duplicates() -> None:
    explicit_id = "8b9e2545-1e90-49ec-a1a1-dd19515ad3ca"
    linked_id = "1eb96811-39fe-47a4-7e25-08de0be1d151"
    image_id = "2eb96811-39fe-47a4-7e25-08de0be1d152"

    async def _rows(_project_id, file_id, *, offset=0, limit=None):
        assert offset == 0
        assert limit is None
        return InlineData(
            title=file_id,
            table=DataTable(
                columns=[DataColumn(name="id", type="BIGINT")],
                rows=[[1]],
                row_count=1,
            ),
        )

    file_service = MagicMock()
    file_service.get_inline_data_rows = AsyncMock(side_effect=_rows)
    chat_session_service = MagicMock()
    chat_session_service.list_artifacts = AsyncMock(
        return_value=[
            SimpleNamespace(artifact_id=explicit_id, artifact_type=ArtifactType.DATATABLE),
            SimpleNamespace(artifact_id=linked_id, artifact_type=ArtifactType.DATATABLE),
            SimpleNamespace(artifact_id=image_id, artifact_type=ArtifactType.IMAGE),
        ]
    )

    tables = await load_chat_working_tables(
        project_id="project-1",
        chat_session_id="chat-1",
        chat_session_service=chat_session_service,
        file_service=file_service,
        working_table_ids=[explicit_id],
    )

    assert [table.name for table in tables] == [
        working_table_name(explicit_id),
        working_table_name(linked_id),
    ]
    assert file_service.get_inline_data_rows.await_count == 2


@pytest.mark.asyncio
async def test_load_skips_unreadable_working_tables() -> None:
    readable_id = "8b9e2545-1e90-49ec-a1a1-dd19515ad3ca"
    missing_id = "1eb96811-39fe-47a4-7e25-08de0be1d151"

    async def _rows(_project_id, file_id, *, offset=0, limit=None):
        if file_id == missing_id:
            raise ValueError("missing")
        return InlineData(
            title="ok",
            table=DataTable(
                columns=[DataColumn(name="id", type="BIGINT")],
                rows=[[1]],
                row_count=1,
            ),
        )

    file_service = MagicMock()
    file_service.get_inline_data_rows = AsyncMock(side_effect=_rows)

    tables = await load_chat_working_tables(
        project_id="project-1",
        chat_session_id=None,
        chat_session_service=None,
        file_service=file_service,
        working_table_ids=[missing_id, readable_id],
    )

    assert [table.name for table in tables] == [working_table_name(readable_id)]
