"""Tests for `NeutralBackedDb` — the harness-storage facade (A2 core).

The facade implements the session-storage surface agno exercises over the
neutral `SessionPersistence` port: the platform stores each agno session row
as an opaque JSON blob; the facade keeps an in-memory working set and proves:

- write-through: every agno session/run mutation lands in the port,
- read-through hydration: a brand-new facade (simulated process restart)
  reconstructs the session from the port,
- no harness-owned file is ever created (the per-project Agno SQLite file is
  retired).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from agno.db.base import SessionType

from kontext.agent.persistence import InMemorySessionPersistence
from kontext.harness.agno.storage import NeutralBackedDb


@pytest.fixture()
def store() -> InMemorySessionPersistence:
    return InMemorySessionPersistence()


@pytest.fixture()
def db(store: InMemorySessionPersistence) -> NeutralBackedDb:
    return NeutralBackedDb(store, label="test")


@pytest.mark.asyncio
async def test_upsert_persists_run_record_through_port(
    db: NeutralBackedDb, store: InMemorySessionPersistence
) -> None:
    """A session upsert followed by a run upsert lands in the port."""
    db.upsert_session(_session_row("sess-1", user_id="user-1"))
    db.upsert_run(
        run={"run_id": "run-1", "status": "paused", "messages": [], "tools": []},
        session_id="sess-1",
    )
    await db.persist_now("sess-1")

    stored = await store.load_harness_state("sess-1")
    assert stored is not None
    row = json.loads(stored)
    assert row["session_id"] == "sess-1"
    assert [run["run_id"] for run in (row.get("runs") or [])] == ["run-1"]
    assert row["runs"][0]["status"] == "paused"


@pytest.mark.asyncio
async def test_new_facade_hydrates_session_from_port(
    db: NeutralBackedDb, store: InMemorySessionPersistence
) -> None:
    """A brand-new facade (fresh process) rebuilds the session from the port."""
    import asyncio

    session = _session_row("sess-1", runs=[{"run_id": "run-1", "status": "completed"}])
    db.upsert_session(session)
    db.upsert_run(run={"run_id": "run-1", "status": "completed"}, session_id="sess-1")
    await db.persist_now("sess-1")

    # Adapter contract: preload before the turn (or read on a worker thread,
    # the production to_thread path). Both must serve the durable row.
    fresh = NeutralBackedDb(store, label="test-restart")
    await fresh.preload("sess-1")
    served = fresh.get_session("sess-1")
    assert served is not None
    assert served.session_id == "sess-1"

    worker = NeutralBackedDb(store, label="test-worker")
    served_worker = await asyncio.to_thread(worker.get_session, "sess-1")
    assert served_worker is not None
    assert served_worker.session_id == "sess-1"


def test_get_session_without_store_is_in_memory_only(
    store: InMemorySessionPersistence,
) -> None:
    """Without a port implementation the facade degrades to in-memory."""
    bare = NeutralBackedDb(None)
    bare.upsert_session(_session_row("sess-x"))
    assert bare.get_session("sess-x") is not None
    assert bare.persistence is None


@pytest.mark.asyncio
async def test_preload_is_idempotent(db: NeutralBackedDb) -> None:
    session = _session_row("sess-1")
    db.upsert_session(session)
    await db.preload("sess-1")  # warm: no-op
    assert db.get_session("sess-1") is not None
    await db.preload("missing-session")  # cold, no store row: no-op miss


@pytest.mark.asyncio
async def test_write_through_preserves_order_even_with_a_slow_store() -> None:
    """A slow first write must not overwrite a newer snapshot.

    The facade queues fire-and-forget writes on one serialized worker, so the
    durable blob reflects the last mutation rather than whichever port call
    finished last.
    """

    class _DelayedFirstWrite(InMemorySessionPersistence):
        calls = 0

        async def save_harness_state(self, session_id: str, state_json: str) -> None:
            type(self).calls += 1
            if type(self).calls == 1:
                await asyncio.sleep(0.05)
            await super().save_harness_state(session_id, state_json)

    store = _DelayedFirstWrite()
    db = NeutralBackedDb(store, label="ordered")
    db.upsert_session(_session_row("sess-1", user_id="first"))
    db.rename_session("sess-1", SessionType.AGENT, "new-name")
    await db.persist_now("sess-1")

    stored = await store.load_harness_state("sess-1")
    assert stored is not None
    assert json.loads(stored)["session_data"]["session_name"] == "new-name"


@pytest.mark.asyncio
async def test_persist_now_flushes_writes_queued_on_another_loop() -> None:
    """The pause seam runs on the request loop after an agent-loop turn.

    Agno mutates the row on the agent thread's own event loop; the request loop
    then flushes the pause snapshot. That flush must not await a task bound to
    the agent loop, and it must still write the newest row.
    """

    class _SlowFirstWrite(InMemorySessionPersistence):
        calls = 0

        async def save_harness_state(self, session_id: str, state_json: str) -> None:
            type(self).calls += 1
            if type(self).calls == 1:
                await asyncio.sleep(0.05)
            await super().save_harness_state(session_id, state_json)

    store = _SlowFirstWrite()
    db = NeutralBackedDb(store, label="cross-loop")

    def agent_loop_turn() -> None:
        async def run() -> None:
            db.upsert_session(_session_row("sess-1", user_id="first"))

        asyncio.run(run())

    await asyncio.to_thread(agent_loop_turn)
    db.rename_session("sess-1", SessionType.AGENT, "new-name")
    await db.persist_now("sess-1")

    stored = await store.load_harness_state("sess-1")
    assert stored is not None
    assert json.loads(stored)["session_data"]["session_name"] == "new-name"


def test_no_harness_file_is_created(
    db: NeutralBackedDb, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The per-project Agno SQLite file is retired: no db file path is used."""
    import agno.db.sqlite.sqlite as agno_sqlite

    def fail_sqlite(*args: object, **kwargs: object) -> None:
        raise AssertionError("Agno SqliteDb must not be instantiated by the adapter")

    monkeypatch.setattr(agno_sqlite, "SqliteDb", fail_sqlite)
    db.upsert_session(_session_row("sess-1"))
    db.upsert_run(run={"run_id": "run-1"}, session_id="sess-1")
    assert not any(tmp_path.iterdir())


def _compaction_row(
    session_id: str,
    compaction_id: str,
    *,
    created_at: int,
    archived: str = "user: hi",
    summary: str = "summary",
) -> dict[str, object]:
    return {
        "compaction_id": compaction_id,
        "session_id": session_id,
        "run_id": f"run-{compaction_id}",
        "owner_id": "agent-1",
        "user_id": "user-1",
        "first_kept_message_id": "message-2",
        "summary": summary,
        "archived_messages": archived,
        "messages_compacted": 2,
        "tokens_before": 1000,
        "tokens_after": 200,
        "created_at": created_at,
    }


@pytest.mark.asyncio
async def test_compaction_records_persist_with_the_session_blob(
    db: NeutralBackedDb, store: InMemorySessionPersistence
) -> None:
    db.upsert_session(_session_row("sess-1"))
    db.upsert_compaction(
        _compaction_row("sess-1", "compaction-1", created_at=100, archived="user: alpha")
    )
    db.upsert_compaction(
        _compaction_row("sess-1", "compaction-2", created_at=200, archived="user: beta")
    )
    await db.persist_now("sess-1")

    stored_json = await store.load_harness_state("sess-1")
    assert stored_json is not None
    stored = json.loads(stored_json)
    assert stored["session_id"] == "sess-1"
    assert [row["compaction_id"] for row in stored["__compactions__"]] == [
        "compaction-1",
        "compaction-2",
    ]

    fresh = NeutralBackedDb(store, label="test-restart")
    await fresh.preload("sess-1")
    assert [row["compaction_id"] for row in fresh.get_compactions_for_session("sess-1")] == [
        "compaction-2",
        "compaction-1",
    ]
    assert [
        row["compaction_id"] for row in fresh.get_compactions_for_session("sess-1", limit=1)
    ] == ["compaction-2"]
    first_record = fresh.get_compaction("compaction-1")
    assert first_record is not None
    assert first_record["summary"] == "summary"
    assert [row["compaction_id"] for row in fresh.search_compactions("sess-1", ["ALPHA"])] == [
        "compaction-1"
    ]
    assert fresh.search_compactions("sess-1", ["missing"]) == []

    # Compaction records are immutable facts: a repeated write is a no-op.
    fresh.upsert_compaction(
        _compaction_row("sess-1", "compaction-1", created_at=999, archived="changed")
    )
    re_upserted_record = fresh.get_compaction("compaction-1")
    assert re_upserted_record is not None
    assert re_upserted_record["created_at"] == 100

    assert fresh.delete_compactions_for_session("sess-1") == 2
    assert fresh.get_compactions_for_session("sess-1") == []
    await fresh.persist_now("sess-1")
    stored_after_json = await store.load_harness_state("sess-1")
    assert stored_after_json is not None
    stored_after = json.loads(stored_after_json)
    assert "__compactions__" not in stored_after


@pytest.mark.asyncio
async def test_delegation_traces_replace_by_delegation_id_and_survive_hydration(
    db: NeutralBackedDb, store: InMemorySessionPersistence
) -> None:
    """Resuming one delegation replaces its own trace without touching others."""
    db.upsert_session(_session_row("sess-1", user_id="user-1"))
    db.append_delegation_trace(
        "sess-1", {"delegation_id": "d-1", "segments": []}, replace_key="d-1"
    )
    db.append_delegation_trace(
        "sess-1", {"delegation_id": "d-2", "segments": []}, replace_key="d-2"
    )
    db.append_delegation_trace(
        "sess-1", {"delegation_id": "d-1", "agent_name": "SQL Agent"}, replace_key="d-1"
    )
    await db.persist_now("sess-1")

    assert db.get_delegation_traces("sess-1") == [
        {"delegation_id": "d-1", "agent_name": "SQL Agent"},
        {"delegation_id": "d-2", "segments": []},
    ]

    fresh = NeutralBackedDb(store, label="test")
    await fresh.preload("sess-1")
    assert fresh.get_delegation_traces("sess-1") == [
        {"delegation_id": "d-1", "agent_name": "SQL Agent"},
        {"delegation_id": "d-2", "segments": []},
    ]


def _session_row(
    session_id: str,
    *,
    user_id: str | None = None,
    runs: list[dict[str, object]] | None = None,  # type: ignore[type-var]
) -> object:
    from agno.session.agent import AgentSession

    # runs is tolerated loosely here on purpose: agno's public constructor
    # wants RunOutput objects, but the facade stores whatever agno hands it
    # (dicts from run.to_dict() on the write path).
    return AgentSession(
        session_id=session_id,
        user_id=user_id,
        runs=runs,  # type: ignore[arg-type]
        session_data={},
    )
