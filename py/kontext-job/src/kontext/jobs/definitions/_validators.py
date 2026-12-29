"""Shared Pydantic field validators for job parameter models."""

from __future__ import annotations

from uuid import UUID


def validate_uuid_string(value: str | None) -> str | None:
    """Accept empty/None or a valid UUID string; raise ValueError otherwise."""
    if value in (None, ""):
        return value
    UUID(value)
    return value
