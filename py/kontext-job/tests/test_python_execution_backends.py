"""Parity between the one-shot backend and the session kernel runner.

Named chat/query sessions execute on the session kernel so consecutive calls
share a namespace; bare runs execute on the one-shot backend so the
per-request memory and workspace limits apply. The two runners must still
produce the same outputs and the same error shape for the same code.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from kontext.common.python_execution.runner import (
    PythonRunnerRequest,
    PythonRunnerResult,
)
from kontext.jobs.definitions.execute_python_script_job import (
    ExecutePythonScriptParams,
    _run_python_script,
    _script_session_id,
)
from kontext.kernel.runner import KernelPythonRunnerBackend
from kontext.kernel.session_runner import SessionRunner
from kontext.kernel.sessions import SessionKernelManager

pytestmark = pytest.mark.asyncio

CELL_CODE = "import math\nvalue = math.sqrt(144)\nprint('parity', int(value))\nvalue\n"
FAILING_CODE = "1 / 0"


def _contents(result: PythonRunnerResult) -> list[object]:
    return [output.get("content") for output in result.outputs]


def _error_kind(error: str | None) -> str:
    assert error, "a failed run must carry an error"
    for line in reversed(error.strip().splitlines()):
        if line.strip():
            return line.strip().split(":", 1)[0].strip()
    return ""


@pytest.mark.asyncio
async def test_one_shot_and_session_runner_produce_the_same_result(
    tmp_path: Path,
) -> None:
    manager = SessionKernelManager(workspace_root=tmp_path)
    await manager.start()
    session_runner = SessionRunner(manager)
    backend = KernelPythonRunnerBackend()
    try:
        session_result = await session_runner.run(
            session_id="chat:parity", code=CELL_CODE, timeout_seconds=120
        )
        one_shot_result = await backend.run(
            PythonRunnerRequest(
                code=CELL_CODE,
                data_payloads={},
                timeout_seconds=120,
                run_id="parity-run",
            )
        )
    finally:
        await manager.shutdown()

    assert session_result.success, session_result.error
    assert one_shot_result.success, one_shot_result.error
    assert _contents(session_result) == _contents(one_shot_result)
    assert _contents(session_result)[-1] == "12.0"


@pytest.mark.asyncio
async def test_one_shot_and_session_runner_fail_the_same_way(
    tmp_path: Path,
) -> None:
    manager = SessionKernelManager(workspace_root=tmp_path)
    await manager.start()
    session_runner = SessionRunner(manager)
    backend = KernelPythonRunnerBackend()
    try:
        session_result = await session_runner.run(
            session_id="chat:parity", code=FAILING_CODE, timeout_seconds=120
        )
        one_shot_result = await backend.run(
            PythonRunnerRequest(
                code=FAILING_CODE,
                data_payloads={},
                timeout_seconds=120,
                run_id="parity-run",
            )
        )
    finally:
        await manager.shutdown()

    assert session_result.success is False
    assert one_shot_result.success is False
    assert _error_kind(session_result.error) == _error_kind(one_shot_result.error)
    assert _error_kind(session_result.error) == "ZeroDivisionError"
    assert _contents(session_result) == _contents(one_shot_result)


def test_script_session_id_is_none_only_for_bare_runs() -> None:
    chat_id = "11111111-1111-1111-1111-111111111111"
    query_id = "22222222-2222-2222-2222-222222222222"

    assert _script_session_id(ExecutePythonScriptParams(code="1")) is None
    assert (
        _script_session_id(ExecutePythonScriptParams(code="1", chat_session_id=chat_id))
        == f"chat:{chat_id}"
    )
    assert (
        _script_session_id(ExecutePythonScriptParams(code="1", query_session_id=query_id))
        == f"query:{query_id}"
    )


async def test_bare_run_uses_one_shot_backend_with_request_limits() -> None:
    class _RecordingBackend:
        def __init__(self) -> None:
            self.requests: list[PythonRunnerRequest] = []

        async def run(self, request: PythonRunnerRequest) -> PythonRunnerResult:
            self.requests.append(request)
            return PythonRunnerResult(
                success=True,
                message="ok",
                error=None,
                outputs=[],
                stdout="",
                stderr="",
            )

    class _UnusedSessionRunner:
        async def run(self, **_kwargs) -> PythonRunnerResult:
            raise AssertionError("a bare run must not use a session kernel")

    backend = _RecordingBackend()
    context = MagicMock()
    context.job_run_id = "run-1"
    context.get_runtime_provider.return_value.create_python_session_runner.return_value = (
        _UnusedSessionRunner()
    )
    parameters = ExecutePythonScriptParams(
        code="1 + 1", memory_limit_mb=1024, workspace_limit_bytes=2097152
    )

    await _run_python_script(
        context=context,
        parameters=parameters,
        data_payloads={},
        host_bridge=None,
        session_id=_script_session_id(parameters),
        backend=backend,
    )

    assert len(backend.requests) == 1
    request = backend.requests[0]
    assert request.memory_limit_mb == 1024
    assert request.workspace_limit_bytes == 2097152
    assert request.run_id == "run-1"
