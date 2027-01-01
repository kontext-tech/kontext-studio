"""Tests for ChartEditor create/save lifecycle."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from kontext.file.charts import ChartEditor, ChartService
from kontext.schema import DataRef

_DATA_ID = "1eb96811-39fe-47a4-7e25-08de0be1d151"
_CHART_1 = "2eb96811-39fe-47a4-7e25-08de0be1d152"
_CHART_2 = "3eb96811-39fe-47a4-7e25-08de0be1d153"
_CHART_NEW = "4eb96811-39fe-47a4-7e25-08de0be1d154"


def _create_response(file_id: str) -> MagicMock:
    response = MagicMock()
    response.file.id = file_id
    return response


@pytest.mark.asyncio
async def test_sequential_create_chart_calls_create_new_files():
    file_service = MagicMock()
    file_service.create_chart = AsyncMock(
        side_effect=[_create_response(_CHART_1), _create_response(_CHART_2)]
    )
    file_service.update_chart = AsyncMock()
    editor = ChartEditor(file_service=file_service, project_id="project-1")
    config = ChartService.create_line_chart_config(title="Chart", x_field="x", y_field="y")
    data_ref = DataRef(data_id=_DATA_ID)

    editor.create_chart(name="First", config=config, data_ref=data_ref)
    await editor.save_chart()
    editor.create_chart(name="Second", config=config, data_ref=data_ref)
    await editor.save_chart()

    assert file_service.create_chart.await_count == 2
    file_service.update_chart.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_chart_after_loading_existing_chart_uses_create_branch():
    file_service = MagicMock()
    file_service.create_chart = AsyncMock(return_value=_create_response(_CHART_NEW))
    file_service.update_chart = AsyncMock()
    editor = ChartEditor(
        chart=MagicMock(),
        file_service=file_service,
        project_id="project-1",
        file_id=_CHART_1,
    )
    config = ChartService.create_line_chart_config(title="Chart", x_field="x", y_field="y")

    editor.create_chart(name="New", config=config, data_ref=DataRef(data_id=_DATA_ID))
    await editor.save_chart()

    assert editor._file_id == _CHART_NEW
    assert file_service.create_chart.await_count == 1
    file_service.update_chart.assert_not_awaited()
