"""Stable human-readable and UUID identifiers for synthetic entities."""

from __future__ import annotations

import uuid

BANKING_NAMESPACE = uuid.UUID("6f1d9c0e-3f6c-4d2a-9a1e-2b7c8d9e0f12")


def make_id(prefix: str, ordinal: int, width: int = 6) -> str:
    if ordinal < 1:
        raise ValueError("ordinal must be positive")
    return f"{prefix}-{ordinal:0{width}d}"


def stable_uuid(namespace: uuid.UUID, *parts: object) -> str:
    return str(uuid.uuid5(namespace, "|".join(str(part) for part in parts)))


def entity_uuid(entity_type: str, ordinal: int) -> str:
    return stable_uuid(BANKING_NAMESPACE, entity_type, ordinal)
