"""Tests for compact notebook listing output."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from kontext.agentic.tools.notebook_tool import NotebookTools
from kontext.common.pagination import PaginatedResult
from kontext.common.protocols import IFileServiceProtocol, IQuerySessionServiceProtocol
from kontext.schema import FileModel


def _notebook_model(index: int, project_id: str) -> FileModel:
    now = datetime.now(UTC).isoformat()
    return FileModel.model_validate(
        {
            "id": f"00000000-0000-4000-8000-{index:012d}",
            "name": f"Notebook {index}.kontext",
            "prefix": ".notebooks",
            "path": f".notebooks/Notebook {index}.kontext",
            "uri": f"file:///Users/example/.kontext/storage/projects/{project_id}/resources/.notebooks/Notebook {index}.kontext",
            "projectId": project_id,
            "fileType": "Notebook",
            "contentType": "application/json",
            "size": 12345,
            "ownerId": "11111111-1111-1111-1111-111111111111",
            "dateCreated": now,
            "dateModified": now,
            "isDeleted": False,
        }
    )


@pytest.mark.asyncio
async def test_list_notebooks_returns_compact_records_and_caps_page_size(sample_project):
    file_service = MagicMock(spec=IFileServiceProtocol)
    file_service.get_notebooks = AsyncMock(
        return_value=PaginatedResult(
            items=[_notebook_model(index, str(sample_project.id)) for index in range(20)],
            total_count=50,
            page=1,
            page_size=20,
        )
    )
    provider = MagicMock()
    provider.get_file_service.return_value = file_service
    provider.get_query_session_service.return_value = MagicMock(spec=IQuerySessionServiceProtocol)
    tools = NotebookTools(project=sample_project, runtime_provider=provider)

    payload = json.loads(await tools.list_notebooks(page_index=1, page_size=50))

    assert file_service.get_notebooks.await_args.kwargs["page_size"] == 20
    assert payload["success"] is True
    assert len(payload["notebooks"]) == 20
    first = payload["notebooks"][0]
    assert set(first) == {
        "id",
        "name",
        "path",
        "projectId",
        "fileType",
        "dateCreated",
        "dateModified",
        "isDeleted",
    }
    assert "uri" not in first
    assert "ownerId" not in first
    assert len(json.dumps(payload)) < 12_000
