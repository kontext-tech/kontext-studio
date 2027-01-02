"""Neutral run-state persistence port.

The agent runtime is stateless compute: run state — the platform-facing message
snapshot and the runtime's own state document — is stored by the platform
through this port, not by runtime-owned databases.

Layout of ownership:

- This module owns the contract: the record DTO and the ``SessionPersistenceProtocol``
  protocol. An in-memory double for tests lives in ``kontext.common.testing``.
- ``kontext-data`` owns the storage implementation (project-scoped SQL tables
  via ``AgentRunStateDataService``).
- The runtime receives an implementation through composition and never owns a
  schema.

Persisted snapshot payloads are wire-shape strings (``ChatMessage.model_dump_json()``)
so the contract stays schema-stable. The runtime state document is versioned
JSON owned by the runtime.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

__all__ = [
    "MessageRecord",
    "SessionPersistenceProtocol",
]


@dataclass(frozen=True)
class MessageRecord:
    """One persisted conversation message in wire shape."""

    session_id: str
    message_json: str
    seq: int | None = None


@runtime_checkable
class SessionPersistenceProtocol(Protocol):
    """Storage port implemented by the platform (``kontext-data``)."""

    async def replace_session_messages(
        self,
        session_id: str,
        records: Sequence[MessageRecord],
    ) -> None:
        """Replace the persisted conversation snapshot for a session.

        Full-snapshot writes keep the store idempotent; implementations may
        apply them as incremental updates against the stored rows.
        """
        ...

    async def list_messages(self, session_id: str) -> list[MessageRecord]:
        """Return the persisted messages ordered by ``seq``."""
        ...

    async def save_runtime_state(self, session_id: str, state_json: str) -> None:
        """Store the runtime's per-session state document (versioned JSON)."""
        ...

    async def load_runtime_state(self, session_id: str) -> str | None:
        """Return the stored runtime state document, if any."""
        ...
