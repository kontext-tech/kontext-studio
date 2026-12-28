from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import BaseModel

from kontext.agentic.core.runtime.tool_execution import (
    RuntimeToolContextImpl,
    ToolBinding,
    execute_tool_call,
)


class _Metadata(BaseModel):
    description: str | None = None


async def _create_title(title: str, metadata: _Metadata | None = None) -> str:
    return json.dumps(
        {
            "title": title,
            "description": metadata.description if metadata is not None else None,
        }
    )


@pytest.mark.asyncio
async def test_tool_arguments_coerce_dicts_into_pydantic_parameters() -> None:
    binding = ToolBinding(
        name="create_title",
        description="",
        parameters={"type": "object", "properties": {}},
        strict=False,
        callable=_create_title,
    )
    record = await execute_tool_call(
        binding=binding,
        tool_call_id="call-1",
        arguments={"title": "Demo", "metadata": {"description": "hello"}},
        runtime_ctx=RuntimeToolContextImpl(session_state=None),
    )

    assert record.tool_call_error is None
    assert record.result is not None
    payload: dict[str, Any] = json.loads(record.result)
    assert payload == {"title": "Demo", "description": "hello"}
