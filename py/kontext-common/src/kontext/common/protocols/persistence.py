"""Neutral run-state persistence port.

The agent runtime is stateless compute: run state — the platform-facing message
snapshot and the runtime's own state document — is stored by the platform
through this port, not by runtime-owned databases.

Layout of ownership:

- This module owns the contract: the record DTO and the ``SessionPersistence``
  protocol, plus an in-memory double for tests.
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
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

__all__ = [
    "InMemorySessionPersistence",
    "MessageRecord",
    "SessionPersistence",
]


@dataclass(frozen=True)
class MessageRecord:
    """One persisted conversation message in wire shape."""

    session_id: str
    message_json: str
    seq: int | None = None


@runtime_checkable
class SessionPersistence(Protocol):
    """Storage port implemented by the platform (``kontext-data``)."""

    async def replace_session_messages(
        self,
        session_id: str,
        records: Sequence[MessageRecord],
    ) -> None:
        """Replace the persisted conversation snapshot for a session.

        Full-snapshot writes keep the store idempotent: the runtime persists the
        authoritative conversation after terminal events, never per delta.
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


@dataclass
class InMemorySessionPersistence:
    """In-memory ``SessionPersistence`` double for tests and conformance runs."""

    messages: dict[str, list[MessageRecord]] = field(default_factory=dict)
    runtime_states: dict[str, str] = field(default_factory=dict)

    async def replace_session_messages(
        self, session_id: str, records: Sequence[MessageRecord]
    ) -> None:
        self.messages[session_id] = list(records)

    async def list_messages(self, session_id: str) -> list[MessageRecord]:
        return list(self.messages.get(session_id, ()))

    async def save_runtime_state(self, session_id: str, state_json: str) -> None:
        self.runtime_states[session_id] = state_json

    async def load_runtime_state(self, session_id: str) -> str | None:
        return self.runtime_states.get(session_id)
