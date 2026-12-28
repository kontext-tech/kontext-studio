"""Externalize generated image outputs into project files.

Python kernels emit matplotlib figures as inline base64 (``type="image"``)
because that is the cheapest wire format across the kernel socket. Base64 in a
tool result or notebook document is expensive downstream: it is persisted in
the notebook file, echoed through UI action payloads, and re-sent to the model
on every subsequent call. Jobs therefore persist image bytes as project files
and replace each output with an ``image_ref`` pointing at the stored file.
"""

from __future__ import annotations

import base64
import logging
from typing import Any

from kontext.common.protocols import IFileServiceProtocol
from kontext.schema import ArtifactProvenance

logger = logging.getLogger(__name__)

__all__ = ["persist_image_outputs"]


async def persist_image_outputs(
    outputs: list[dict[str, Any]],
    *,
    file_service: IFileServiceProtocol | None,
    project_id: str,
    owner_id: str | None = None,
    provenance: ArtifactProvenance | None = None,
) -> list[dict[str, Any]]:
    """Replace inline base64 image outputs with file-backed ``image_ref`` outputs."""
    if not outputs:
        return outputs

    converted: list[dict[str, Any]] = []
    for output in outputs:
        if not isinstance(output, dict) or output.get("type") != "image":
            converted.append(output)
            continue

        content = output.get("content")
        mime_type = str(output.get("mimeType") or output.get("mime_type") or "image/png")
        if not isinstance(content, str) or not content or file_service is None:
            converted.append(output)
            continue

        try:
            image_bytes = base64.b64decode(content, validate=True)
            stored = await file_service.create_generated_image(
                project_id,
                image_bytes,
                mime_type=mime_type,
                owner_id=owner_id,
                provenance=provenance,
            )
        except Exception:
            logger.warning(
                "Failed to persist generated image output; leaving inline image in result",
                exc_info=True,
            )
            converted.append(output)
            continue

        converted.append(
            {
                "type": "image_ref",
                "mimeType": mime_type,
                "fileId": str(stored.id),
                "name": str(stored.name),
            }
        )
    return converted
