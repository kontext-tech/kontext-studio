"""Neutral run-state persistence (`kontext.common.protocols.SessionPersistenceProtocol`).

This service is the *storage implementation* of the neutral persistence port:
the agent runtime stays stateless compute, and the platform stores the
wire-shaped conversation snapshot plus the runtime's state document here.
See `kontext.common.protocols.persistence` for the contract.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any
from uuid import uuid4

from kontext.common.protocols import MessageRecord

from .base_service import ProjectDataService
from .models import AgentRunMessage, AgentRuntimeState


class AgentRunStateDataService(ProjectDataService):
    """Project-scoped storage implementing the neutral persistence port."""

    # ------------------------------------------------------------------
    # Message snapshot
    # ------------------------------------------------------------------

    async def replace_session_messages(
        self, session_id: str, records: Sequence[MessageRecord]
    ) -> None:
        await asyncio.to_thread(self._replace_messages_sync, session_id, records)

    async def list_messages(self, session_id: str) -> list[MessageRecord]:
        return await asyncio.to_thread(self._list_messages_sync, session_id)

    # ------------------------------------------------------------------
    # Runtime state document (versioned JSON)
    # ------------------------------------------------------------------

    async def save_runtime_state(self, session_id: str, state_json: str) -> None:
        await asyncio.to_thread(self._save_runtime_state_sync, session_id, state_json)

    async def load_runtime_state(self, session_id: str) -> str | None:
        return await asyncio.to_thread(self._load_runtime_state_sync, session_id)

    # ------------------------------------------------------------------
    # Sync internals
    # ------------------------------------------------------------------

    def _replace_messages_sync(self, session_id: str, records: Sequence[MessageRecord]) -> None:
        with self._session_scope() as session:
            existing = {
                int(row.seq): row
                for row in session.query(AgentRunMessage)
                .filter(AgentRunMessage.session_id == session_id)
                .all()
            }
            desired = {
                record.seq if record.seq is not None else index: record.message_json
                for index, record in enumerate(records)
            }
            for seq, row in existing.items():
                if seq not in desired:
                    session.delete(row)
            for seq, message_json in desired.items():
                row = existing.get(seq)
                if row is None:
                    session.add(
                        AgentRunMessage(
                            id=uuid4(),
                            session_id=session_id,
                            seq=seq,
                            message_json=message_json,
                        )
                    )
                elif row.message_json != message_json:
                    row.message_json = message_json

    def _list_messages_sync(self, session_id: str) -> list[MessageRecord]:
        with self._session_scope() as session:
            rows = (
                session.query(AgentRunMessage)
                .filter(AgentRunMessage.session_id == session_id)
                .order_by(AgentRunMessage.seq.asc())
                .all()
            )
            return [
                MessageRecord(
                    session_id=str(row.session_id),
                    message_json=row.message_json,
                    seq=int(row.seq),
                )
                for row in rows
            ]

    def _save_runtime_state_sync(self, session_id: str, state_json: str) -> None:
        with self._session_scope() as session:
            row = session.get(AgentRuntimeState, session_id)
            if row is None:
                row = AgentRuntimeState(session_id=session_id, state_json=state_json)
                session.add(row)
            else:
                row.state_json = state_json

    def _load_runtime_state_sync(self, session_id: str) -> str | None:
        with self._session_scope() as session:
            row = session.get(AgentRuntimeState, session_id)
            return row.state_json if row else None


def delete_run_state_rows(session: Any, session_id: str) -> None:
    """Delete all neutral run-state rows of a chat session in the caller's txn.

    Single point of truth for the cascade: used by `ChatSessionDataService`
    so the chat-delete path stays one transaction with the session soft-delete.
    """
    session.query(AgentRunMessage).filter(AgentRunMessage.session_id == session_id).delete(
        synchronize_session=False
    )
    runtime_row = session.get(AgentRuntimeState, session_id)
    if runtime_row is not None:
        session.delete(runtime_row)
