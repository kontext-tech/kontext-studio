"""Read-only inspection of notebook Python-block execution state."""

from __future__ import annotations

import logging
from uuid import UUID

from kontext.common.protocols import IFileServiceProtocol
from kontext.file.notebook.editor import NotebookEditor
from kontext.jobs import ExecutionRunService
from kontext.schema import CodeBlock


async def inspect_notebook_python_state(
    *,
    file_service: IFileServiceProtocol,
    project_id: str,
    notebook_id: str,
    logger: logging.Logger,
) -> dict[str, object]:
    """Build the read-only Python-block state payload for one notebook."""
    payload: dict[str, object] = {"success": False, "notebookId": notebook_id}
    try:
        editor = NotebookEditor(
            file_service=file_service,
            logger=logger,
            project_id=project_id,
        )
        await editor.load_notebook_from_file(project_id, notebook_id)
        notebook = editor.get_notebook()
    except Exception as exc:
        payload["error"] = f"Failed to load notebook {notebook_id}: {exc!s}"
        logger.error(payload["error"], exc_info=True)
        return payload

    python_blocks: list[dict[str, object]] = []
    recent_runs_by_block: dict[str, dict[str, object]] = {}
    recent_runs_error: str | None = None
    try:
        recent_runs = await ExecutionRunService().list_recent_notebook_python_runs_async(
            project_id=UUID(str(project_id)),
            notebook_id=notebook_id,
            limit=10,
        )
        # Most recent first: keep the first (newest) run per block, which
        # also preserves newest-first order across blocks.
        for run in recent_runs:
            recent_runs_by_block.setdefault(str(run.get("blockId") or ""), run)
    except Exception as exc:
        recent_runs_error = str(exc)
        logger.warning(
            "Failed to list recent notebook Python runs for notebook %s: %s",
            notebook_id,
            exc,
        )

    for notebook_block in notebook.blocks:
        block_root = notebook_block.root
        if not isinstance(block_root, CodeBlock):
            continue
        block_language = getattr(block_root.data.language, "value", block_root.data.language)
        if str(block_language).lower() != "python":
            continue

        block_id = str(block_root.id)
        outputs = block_root.data.outputs or []
        is_executing = bool(block_root.data.is_executing)
        last_executed = block_root.data.last_executed
        state = "executing" if is_executing else "executed" if last_executed else "unexecuted"
        recent_run = recent_runs_by_block.get(block_id)
        python_blocks.append(
            {
                "blockId": block_id,
                "title": block_root.data.title,
                "executionState": state,
                "isExecuting": is_executing,
                "outputCount": len(outputs),
                "lastExecuted": last_executed,
                "recentRunId": (recent_run or {}).get("runId"),
            }
        )

    unexecuted = [
        block["blockId"] for block in python_blocks if block["executionState"] == "unexecuted"
    ]
    ordered_recent_runs = list(recent_runs_by_block.values())
    payload.update(
        {
            "success": True,
            "pythonBlocks": python_blocks,
            "recentExecutionRuns": ordered_recent_runs,
            "hasUnexecutedBlocks": bool(unexecuted),
            "unexecutedBlockIds": unexecuted,
            "message": (
                f"Notebook {notebook_id} has {len(unexecuted)} unexecuted Python block(s)."
                if unexecuted
                else f"All {len(python_blocks)} Python block(s) in notebook {notebook_id} carry execution state."
            ),
        }
    )
    if recent_runs_error is not None:
        payload["recentExecutionRunsError"] = recent_runs_error
    latest_recent_run = next(iter(recent_runs_by_block.values()), None)
    if unexecuted and latest_recent_run and str(latest_recent_run.get("runId") or ""):
        payload["persistHint"] = (
            "A recent managed run exists for this notebook; attach it to a block with "
            "`persist_python_execution_state(notebook_id, block_id, execution_run_id)` "
            "using the `runId`/`recentRunId` recorded above."
        )
    return payload
