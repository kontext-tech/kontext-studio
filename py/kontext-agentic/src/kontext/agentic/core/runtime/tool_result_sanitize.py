"""Model-facing sanitization of tool results.

Tool results serve two audiences with different needs: the UI snapshot keeps
the full typed payload (including artifact mutation ``actions`` and inline
outputs), while the model only needs a compact, bounded representation.
Shipping UI payloads and base64 images back into the model context bloats
every subsequent call, so ``sanitize_tool_result_content`` is applied when
assembling model messages (and summaries), never to the stored snapshot.
"""

from __future__ import annotations

import json

__all__ = ["MAX_MODEL_TOOL_RESULT_CHARS", "sanitize_tool_result_content"]

#: Upper bound on a single tool result sent to the model. Large payloads are
#: truncated with an explicit marker so the model knows to request detail by ID.
MAX_MODEL_TOOL_RESULT_CHARS = 12_000

_INLINE_IMAGE_NOTE = (
    "Image output omitted from model context; it is stored as a project artifact "
    "and referenced by id in the notebook/result."
)


def _inline_image_summary(node: dict[str, object]) -> dict[str, object]:
    content = node.get("content")
    encoded_length = len(content) if isinstance(content, str) else 0
    return {
        "type": "image",
        "mimeType": node.get("mimeType") or "image/png",
        "omitted": True,
        "approxBytes": max(0, (encoded_length * 3) // 4),
        "note": _INLINE_IMAGE_NOTE,
    }


def _sanitize_node(node: object) -> object:
    if isinstance(node, list):
        return [_sanitize_node(item) for item in node]
    if not isinstance(node, dict):
        return node

    # UI-only artifact mutation payloads (block upserts, chart updates, …) are
    # consumed by stream events and never useful to the model.
    cleaned = {key: value for key, value in node.items() if key != "actions"}
    if cleaned.get("type") == "image" and isinstance(cleaned.get("content"), str):
        cleaned = _inline_image_summary(cleaned)
    return {key: _sanitize_node(value) for key, value in cleaned.items()}


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    omitted = len(text) - max_chars
    marker = (
        f"\n...[tool result truncated: {omitted} more chars omitted to protect the "
        "model context; re-query a specific id or narrower slice for details]"
    )
    return text[:max_chars] + marker


def sanitize_tool_result_content(
    content: str,
    *,
    max_chars: int = MAX_MODEL_TOOL_RESULT_CHARS,
) -> str:
    """Return a compact, bounded tool result suitable for model history."""
    if not content:
        return content

    try:
        parsed = json.loads(content)
    except (TypeError, ValueError):
        parsed = None

    if isinstance(parsed, (dict, list)):
        sanitized = json.dumps(_sanitize_node(parsed), ensure_ascii=False, separators=(",", ":"))
    else:
        sanitized = content

    return _truncate(sanitized, max_chars)
