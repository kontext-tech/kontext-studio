"""Trigger lookups must survive a duplicated (job, type, actor) row.

Two concurrent runs can both miss the existing trigger and insert one, and the
tables carry no unique constraint to stop them. Nothing prevents the duplicate,
but every later lookup has to tolerate it: a single-row fetch raised
``MultipleResultsFound`` and took down every run for that job from then on.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from kontext.common.config import reset_config
from kontext.data.database import get_engine, get_sync_session_for_project
from kontext.data.job_run_service import JobRunDataService
from kontext.data.job_trigger_service import JobTriggerDataService
from kontext.data.migrations import run_local_migrations
from kontext.data.models import Job, JobTrigger
from kontext.schema import JobTriggerType


@pytest.fixture
def project_db(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'project.db'}"
    monkeypatch.setenv("KONTEXT_PROJECT_DB_URL", url)
    reset_config()
    get_engine.cache_clear()
    run_local_migrations(url)
    try:
        yield url
    finally:
        reset_config()
        get_engine.cache_clear()


def _seed_duplicate_trigger(project_id: UUID, job_id: UUID) -> tuple[UUID, UUID]:
    """Insert one job with two triggers that share job, type, and actor."""
    base = datetime.now(timezone.utc)
    session = get_sync_session_for_project(str(project_id))
    try:
        session.add(Job(id=job_id, project_id=project_id, name="population", type="test.job"))
        earliest = JobTrigger(
            job_id=job_id,
            trigger_type=JobTriggerType.INTERACTIVE.value,
            configuration="{}",
            created_at=base,
        )
        later = JobTrigger(
            job_id=job_id,
            trigger_type=JobTriggerType.INTERACTIVE.value,
            configuration="{}",
            created_at=base + timedelta(seconds=1),
        )
        session.add_all([earliest, later])
        session.commit()
        return earliest.id, later.id
    finally:
        session.close()


def _trigger_count(project_id: UUID, job_id: UUID) -> int:
    session = get_sync_session_for_project(str(project_id))
    try:
        return (
            session.query(JobTrigger)
            .filter(JobTrigger.job_id == job_id, JobTrigger.is_deleted == False)  # noqa: E712
            .count()
        )
    finally:
        session.close()


def test_get_or_create_trigger_returns_the_earliest_duplicate(project_db) -> None:
    project_id, job_id = uuid4(), uuid4()
    earliest_id, _ = _seed_duplicate_trigger(project_id, job_id)

    service = JobTriggerDataService(str(project_id))
    trigger = service._get_or_create_trigger_sync(
        job_id=job_id, trigger_type=JobTriggerType.INTERACTIVE
    )

    assert trigger.id == str(earliest_id)
    assert _trigger_count(project_id, job_id) == 2


def test_create_run_reuses_the_earliest_duplicate_trigger(project_db) -> None:
    project_id, job_id = uuid4(), uuid4()
    earliest_id, _ = _seed_duplicate_trigger(project_id, job_id)

    service = JobRunDataService(str(project_id))
    run = service._create_run_sync(job_id=job_id, trigger_type=JobTriggerType.INTERACTIVE)

    assert run.job_trigger_id == str(earliest_id)
