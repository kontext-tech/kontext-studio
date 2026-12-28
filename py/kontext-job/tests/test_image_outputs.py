from __future__ import annotations

import base64
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from kontext.jobs.image_outputs import persist_image_outputs
from kontext.schema import ArtifactOrigin, ArtifactProvenance


def _image_output(payload: bytes) -> dict[str, str]:
    return {
        "type": "image",
        "mimeType": "image/png",
        "content": base64.b64encode(payload).decode("ascii"),
    }


@pytest.mark.asyncio
async def test_persist_image_outputs_replaces_base64_with_file_reference() -> None:
    file_service = MagicMock()
    file_service.create_generated_image = AsyncMock(
        return_value=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111", name="output-abc.png"
        )
    )
    provenance = ArtifactProvenance(origin=ArtifactOrigin.NOTEBOOKRUN)

    outputs = [
        {"type": "text", "mimeType": "text/plain", "content": "hello"},
        _image_output(b"fake-png-bytes"),
    ]
    converted = await persist_image_outputs(
        outputs,
        file_service=file_service,
        project_id="22222222-2222-2222-2222-222222222222",
        provenance=provenance,
    )

    assert converted[0] == outputs[0]
    assert converted[1] == {
        "type": "image_ref",
        "mimeType": "image/png",
        "fileId": "11111111-1111-1111-1111-111111111111",
        "name": "output-abc.png",
    }
    await_args = file_service.create_generated_image.await_args
    assert await_args is not None
    assert await_args.args == ("22222222-2222-2222-2222-222222222222", b"fake-png-bytes")
    assert await_args.kwargs["mime_type"] == "image/png"
    assert await_args.kwargs["provenance"] == provenance


@pytest.mark.asyncio
async def test_persist_image_outputs_falls_back_when_storage_fails() -> None:
    file_service = MagicMock()
    file_service.create_generated_image = AsyncMock(side_effect=RuntimeError("storage down"))
    outputs = [_image_output(b"fake-png-bytes")]

    converted = await persist_image_outputs(
        outputs,
        file_service=file_service,
        project_id="22222222-2222-2222-2222-222222222222",
    )

    assert converted == outputs


@pytest.mark.asyncio
async def test_persist_image_outputs_without_file_service_keeps_output() -> None:
    outputs = [_image_output(b"fake-png-bytes")]

    converted = await persist_image_outputs(
        outputs,
        file_service=None,
        project_id="22222222-2222-2222-2222-222222222222",
    )

    assert converted == outputs
