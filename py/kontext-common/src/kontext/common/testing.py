"""In-memory test doubles for shared contracts."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from .protocols.persistence import MessageRecord

__all__ = ["InMemorySessionPersistence"]


@dataclass
class InMemorySessionPersistence:
    """In-memory ``SessionPersistenceProtocol`` double for tests and conformance runs."""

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
