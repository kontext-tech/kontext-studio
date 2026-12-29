"""Small text normalization helpers."""

from __future__ import annotations

from typing import Any


def optional_str(value: Any) -> str | None:
    """Strip a value to a non-empty string, or return None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None
