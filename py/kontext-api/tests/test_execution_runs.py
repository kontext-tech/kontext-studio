import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from kontext.api.dependencies import AuthContext
from kontext.api.main import app
from kontext.api.routers.runs import RUN_WRITE_AUTH
from kontext.api.services.execution_runs import ResolvedExecutionRunInput
from kontext.common.jobs.trigger_actor import user_actor
from kontext.jobs.lifecycle import ExecutionLifecycleService
from kontext.jobs.runs import (
    infer_execution_run_kind,
    map_job_run_status,
    project_execution_run,
)
from kontext.schema import (
    AccessLevel,
    EventData,
    ExecutionRunKind,
    ExecutionRunModel,
    ExecutionRunStatus,
    JobModel,
    JobRetryStrategy,
    JobRunModel,
    JobRunStatus,
    ProjectConfiguration,
    ProjectModel,
    RunEvent,
    RunPausedEventData,
    RunTokenUsage,
    RunUsageEventData,
    SimpleRunEvent,
)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test_secret_key_for_execution_run_tests")
    return TestClient(app)


def _mock_project(project_id: str) -> ProjectModel:
    return ProjectModel(
        access_level=AccessLevel("Private"),
        date_created=datetime.now(UTC),
        id=project_id,
        project_name="Test Project",
        project_code="TEST",
        owner_id=str(uuid.uuid4()),
        is_deleted=False,
        configuration=ProjectConfiguration(
            allowed_file_types=[],
            features=[],
        ),
    )


def _mock_job(*, project_id: str, name: str, job_type: str) -> JobModel:
    return JobModel(
        id=str(uuid.uuid4()),
        name=name,
        type=job_type,
        description=None,
        schedule=None,
        parameters=None,
        timeout=300,
        is_enabled=True,
        retry_strategy=JobRetryStrategy.NONE,
        retry_limit=0,
        project_id=project_id,
        project_name="Test Project",
        owner_id=str(uuid.uuid4()),
        date_created=datetime.now(UTC),
        date_modified=None,
        last_run_status=None,
        last_run_date=None,
        next_run_date=None,
        total_runs=0,
        successful_runs=0,
        failed_runs=0,
        in_progress_runs=0,
        total_run_duration_seconds=None,
    )


def test_execution_run_projection_maps_query_job():
    run = JobRunModel(
        id=str(uuid.uuid4()),
        job_id=str(uuid.uuid4()),
        project_id=str(uuid.uuid4()),
        owner_id=str(uuid.uuid4()),
        status=JobRunStatus.DISPATCHED,
        attempt_count=0,
        created_at=datetime.now(UTC),
        job=_mock_job(
            project_id=str(uuid.uuid4()),
            name="Execute Query",
            job_type="python.jobs.ExecuteQueryJob",
        ),
    )

    projected = project_execution_run(run)

    assert infer_execution_run_kind(run).value == "query"
    assert map_job_run_status(JobRunStatus.DISPATCHED) == ExecutionRunStatus.STARTING
    assert projected.kind.value == "query"
    assert projected.status == ExecutionRunStatus.STARTING


def test_execution_run_projection_infers_notebook_waiting_input():
    run = JobRunModel(
        id=str(uuid.uuid4()),
        job_id=str(uuid.uuid4()),
        project_id=str(uuid.uuid4()),
        owner_id=str(uuid.uuid4()),
        status=JobRunStatus.RUNNING,
        attempt_count=0,
        created_at=datetime.now(UTC),
        result_data=('{"status":"waiting_input","is_paused":true,"needs_external_execution":true}'),
        job=_mock_job(
            project_id=str(uuid.uuid4()),
            name="Execute Notebook",
            job_type="python.jobs.ExecutePythonScriptJob",
        ),
    )

    projected = project_execution_run(run)

    assert infer_execution_run_kind(run).value == "notebook"
    assert map_job_run_status(JobRunStatus.RUNNING, job_run=run) == (
        ExecutionRunStatus.WAITINGINPUT
    )
    assert projected.kind.value == "notebook"
    assert projected.status == ExecutionRunStatus.WAITINGINPUT


def test_cancel_run_endpoint_returns_cancelled_run(client: TestClient):
    project_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    mock_auth = AuthContext(
        project=_mock_project(project_id),
        user=MagicMock(id=user_id),
    )

    cancelled = ExecutionRunModel(
        id=run_id,
        project_id=project_id,
        owner_id=str(uuid.uuid4()),
        kind=ExecutionRunKind.QUERY,
        status=ExecutionRunStatus.CANCELLED,
        created_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
        error_message="Cancelled by user",
    )

    app.dependency_overrides[RUN_WRITE_AUTH.dependency] = lambda: mock_auth
    with patch(
        "kontext.api.routers.runs.ExecutionRunService.cancel_run_async",
        new=AsyncMock(return_value=cancelled),
    ) as cancel_run_async:
        try:
            response = client.post(
                f"/runs/{run_id}/cancel?projectId={project_id}",
                json={"reason": "User requested cancellation"},
            )
        finally:
            app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    cancel_run_async.assert_awaited_once()
    await_args = cancel_run_async.await_args
    assert await_args is not None
    assert await_args.kwargs["requested_by"] == user_actor(str(user_id))


def test_submit_run_input_endpoint_accepts_agent_waiting_input_run(client: TestClient):
    project_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    owner_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    mock_auth = AuthContext(
        project=_mock_project(project_id),
        user=MagicMock(id=owner_id),
    )

    waiting_run = ExecutionRunModel(
        id=run_id,
        project_id=project_id,
        owner_id=owner_id,
        kind=ExecutionRunKind.AGENT,
        status=ExecutionRunStatus.WAITINGINPUT,
        created_at=datetime.now(UTC),
    )

    app.dependency_overrides[RUN_WRITE_AUTH.dependency] = lambda: mock_auth
    with (
        patch(
            "kontext.api.routers.runs.validate_run_input_request_async",
            new=AsyncMock(
                return_value=ResolvedExecutionRunInput(
                    run=waiting_run,
                    chat_session_id=uuid.UUID(session_id),
                    paused_run_id=None,
                )
            ),
        ),
        patch(
            "kontext.api.routers.runs.resume_execution_run_input_async",
            new=AsyncMock(),
        ) as resume_mock,
        patch(
            "kontext.api.routers.runs.ExecutionRunService.get_run_async",
            new=AsyncMock(return_value=waiting_run),
        ),
    ):
        try:
            response = client.post(
                f"/runs/{run_id}/input?projectId={project_id}",
                json={
                    "chatSessionId": session_id,
                    "toolOutputs": [
                        {
                            "toolCallId": str(uuid.uuid4()),
                            "toolName": "python",
                            "result": "ok",
                        }
                    ],
                },
            )
        finally:
            app.dependency_overrides.clear()

    assert response.status_code == 202
    assert response.json()["status"] == "waiting_input"
    assert resume_mock.await_count == 1


def test_submit_run_input_endpoint_uses_persisted_run_context_without_chat_session_id(
    client: TestClient,
):
    project_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    owner_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    mock_auth = AuthContext(
        project=_mock_project(project_id),
        user=MagicMock(id=owner_id),
    )

    waiting_run = ExecutionRunModel(
        id=run_id,
        project_id=project_id,
        owner_id=owner_id,
        kind=ExecutionRunKind.AGENT,
        status=ExecutionRunStatus.WAITINGINPUT,
        created_at=datetime.now(UTC),
    )

    app.dependency_overrides[RUN_WRITE_AUTH.dependency] = lambda: mock_auth
    with (
        patch(
            "kontext.api.routers.runs.validate_run_input_request_async",
            new=AsyncMock(
                return_value=ResolvedExecutionRunInput(
                    run=waiting_run,
                    chat_session_id=uuid.UUID(session_id),
                    paused_run_id="paused-run-1",
                )
            ),
        ),
        patch(
            "kontext.api.routers.runs.resume_execution_run_input_async",
            new=AsyncMock(),
        ) as resume_mock,
        patch(
            "kontext.api.routers.runs.ExecutionRunService.get_run_async",
            new=AsyncMock(return_value=waiting_run),
        ),
    ):
        try:
            response = client.post(
                f"/runs/{run_id}/input?projectId={project_id}",
                json={
                    "toolOutputs": [
                        {
                            "toolCallId": str(uuid.uuid4()),
                            "toolName": "python",
                            "result": "ok",
                        }
                    ],
                },
            )
        finally:
            app.dependency_overrides.clear()

    assert response.status_code == 202
    assert resume_mock.await_count == 1
    assert resume_mock.await_args is not None
    _, kwargs = resume_mock.await_args
    assert str(kwargs["chat_session_id"]) == session_id
    assert kwargs["paused_run_id"] == "paused-run-1"


def test_submit_run_input_endpoint_rejects_invalid_run_state(client: TestClient):
    project_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    owner_id = str(uuid.uuid4())
    mock_auth = AuthContext(
        project=_mock_project(project_id),
        user=MagicMock(id=owner_id),
    )

    app.dependency_overrides[RUN_WRITE_AUTH.dependency] = lambda: mock_auth
    with patch(
        "kontext.api.routers.runs.validate_run_input_request_async",
        new=AsyncMock(side_effect=HTTPException(status_code=409, detail="not waiting")),
    ):
        try:
            response = client.post(
                f"/runs/{run_id}/input?projectId={project_id}",
                json={
                    "chatSessionId": str(uuid.uuid4()),
                    "toolOutputs": [
                        {
                            "toolCallId": str(uuid.uuid4()),
                            "toolName": "python",
                            "result": "ok",
                        }
                    ],
                },
            )
        finally:
            app.dependency_overrides.clear()

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_validate_run_input_request_resolves_persisted_context():
    project_id = uuid.uuid4()
    run_id = uuid.uuid4()
    owner_id = uuid.uuid4()
    session_id = uuid.uuid4()

    waiting_run = ExecutionRunModel(
        id=str(run_id),
        project_id=str(project_id),
        owner_id=str(owner_id),
        kind=ExecutionRunKind.AGENT,
        status=ExecutionRunStatus.WAITINGINPUT,
        created_at=datetime.now(UTC),
    )
    session = MagicMock(owner_id=owner_id)
    run_context = MagicMock(
        chat_session_id=session_id,
        agent_runtime_run_id="paused-run-2",
    )

    service = ExecutionLifecycleService()
    with (
        patch(
            "kontext.jobs.lifecycle.ExecutionRunService.get_run_async",
            new=AsyncMock(return_value=waiting_run),
        ),
        patch(
            "kontext.jobs.lifecycle.ExecutionRunContextDataService.get_by_run_id_async",
            new=AsyncMock(return_value=run_context),
        ),
    ):
        resolved = await service.validate_run_input_request_async(
            project_id=project_id,
            run_id=run_id,
            request=MagicMock(chat_session_id=None, tool_outputs=[MagicMock()]),
            user_id=owner_id,
            get_chat_session=AsyncMock(return_value=session),
        )

    assert resolved.run == waiting_run
    assert resolved.chat_session_id == session_id
    assert resolved.paused_run_id == "paused-run-2"


@pytest.mark.asyncio
async def test_persist_agent_execution_event_enriches_pause_with_platform_run_id():
    project_id = uuid.uuid4()
    platform_run_id = uuid.uuid4()
    chat_session_id = uuid.uuid4()

    event = SimpleRunEvent(
        event_type=RunEvent.RUNPAUSED,
        content="Run paused for external execution",
        event_data=EventData(
            RunPausedEventData(
                run_id="agent-run-1",
                tool_calls=[],
            )
        ),
    )

    service = ExecutionLifecycleService()
    with (
        patch(
            "kontext.jobs.lifecycle.JobRunDataService.update_status_async",
            new=AsyncMock(),
        ),
        patch(
            "kontext.jobs.lifecycle.JobRunLogDataService.add_log_async",
            new=AsyncMock(),
        ),
        patch(
            "kontext.jobs.lifecycle.ExecutionRunContextDataService.upsert_context_async",
            new=AsyncMock(),
        ),
    ):
        persisted = await service.persist_agent_execution_event_async(
            project_id=project_id,
            platform_run_id=platform_run_id,
            chat_session_id=chat_session_id,
            event=event,
        )

    assert persisted.event_data is not None
    pause_data = persisted.event_data.root
    assert isinstance(pause_data, RunPausedEventData)
    assert pause_data.platform_run_id == str(platform_run_id)


@pytest.mark.asyncio
async def test_persist_agent_execution_event_ignores_member_completions():
    project_id = uuid.uuid4()
    platform_run_id = uuid.uuid4()
    chat_session_id = uuid.uuid4()
    event = SimpleRunEvent(
        event_type=RunEvent.RUNCOMPLETED,
        content="Member finished.",
        event_data=EventData(
            root=RunUsageEventData(
                agent_id="agent-1-member-1",
                agent_name="Member",
                parent_run_id="coordinator-run",
                usage=RunTokenUsage(input_tokens=10, output_tokens=5, total_tokens=15),
            )
        ),
    )
    update_status = AsyncMock()
    upsert_context = AsyncMock()
    add_log = AsyncMock()
    workflow_status = AsyncMock()
    with (
        patch(
            "kontext.jobs.lifecycle.JobRunDataService.update_status_async",
            new=update_status,
        ),
        patch(
            "kontext.jobs.lifecycle.JobRunLogDataService.add_log_async",
            new=add_log,
        ),
        patch(
            "kontext.jobs.lifecycle.ExecutionRunContextDataService.upsert_context_async",
            new=upsert_context,
        ),
        patch(
            "kontext.jobs.lifecycle.WorkflowOrchestrationService.handle_run_status_change_async",
            new=workflow_status,
        ),
    ):
        persisted = await ExecutionLifecycleService().persist_agent_execution_event_async(
            project_id=project_id,
            platform_run_id=platform_run_id,
            chat_session_id=chat_session_id,
            event=event,
        )

    assert persisted is event
    update_status.assert_not_awaited()
    upsert_context.assert_not_awaited()
    add_log.assert_not_awaited()
    workflow_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_apply_resumed_agent_event_ignores_member_completions():
    project_id = uuid.uuid4()
    run_id = uuid.uuid4()
    chat_session_id = uuid.uuid4()
    event = SimpleRunEvent(
        event_type=RunEvent.RUNCOMPLETED,
        content="Member finished.",
        event_data=EventData(
            root=RunUsageEventData(
                agent_id="agent-1-member-1",
                agent_name="Member",
                parent_run_id="coordinator-run",
                usage=RunTokenUsage(input_tokens=10, output_tokens=5, total_tokens=15),
            )
        ),
    )
    update_status = AsyncMock()
    upsert_context = AsyncMock()
    add_log = AsyncMock()
    workflow_status = AsyncMock()
    with (
        patch(
            "kontext.jobs.lifecycle.JobRunDataService.update_status_async",
            new=update_status,
        ),
        patch(
            "kontext.jobs.lifecycle.ExecutionRunContextDataService.upsert_context_async",
            new=upsert_context,
        ),
        patch(
            "kontext.jobs.lifecycle.JobRunLogDataService.add_log_async",
            new=add_log,
        ),
        patch(
            "kontext.jobs.lifecycle.WorkflowOrchestrationService.handle_run_status_change_async",
            new=workflow_status,
        ),
    ):
        await ExecutionLifecycleService().apply_resumed_agent_event_async(
            project_id=project_id,
            run_id=run_id,
            chat_session_id=chat_session_id,
            event=event,
        )

    update_status.assert_not_awaited()
    upsert_context.assert_not_awaited()
    add_log.assert_not_awaited()
    workflow_status.assert_not_awaited()


def test_run_write_auth_requires_job_update_only():
    """Cancelling/retrying/submitting input for a run is a job-run operation.

    The write dependency must not be satisfiable by a query-session permission:
    query sessions are closed/deleted through their own endpoints, not via the
    run-cancel/retry surface.
    """
    from kontext.auth import JobPermissions, QuerySessionPermissions

    permissions = [
        cell
        for cell in RUN_WRITE_AUTH.dependency.__closure__
        if isinstance(cell.cell_contents, list)
    ]
    assert len(permissions) == 1
    required = permissions[0].cell_contents

    assert required == [JobPermissions.UPDATE]
    assert QuerySessionPermissions.UPDATE not in required
