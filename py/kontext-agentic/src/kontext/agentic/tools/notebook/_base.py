"""NotebookTools core: editor handle, editor lock, operation executor, and
shared data-table/handle plumbing."""

import asyncio
from contextlib import suppress
from typing import Any
from uuid import uuid4

from kontext.agentic.core import RuntimeToolContextProtocol
from kontext.common.protocols import FileServiceProtocol
from kontext.common.python_execution.helpers import (
    extract_kontext_load_data_ids,
    is_kontext_data_alias,
)
from kontext.file.notebook.editor import NotebookEditor
from kontext.jobs import PythonExecutionService
from kontext.jobs.notebook_python_execution import collect_sql_data_table_ids
from kontext.schema import (
    ArtifactType,
    CodeExecutionOutput,
    CodeLanguage,
    DataRef,
    InlineData,
    NotebookBlock,
    NotebookBlockResult,
    PythonExecutionTargetType,
    SqlBlock,
    SqlBlockData,
)

from ..kontext_toolkit import KontextToolkit


class NotebookCoreMixin(KontextToolkit):
    """Editor handle, editor lock, operation executor, and shared data plumbing.

    The concrete `NotebookTools` class owns the constructor; the attributes it
    builds are declared here so every mixin type-checks against them.
    """

    editor: NotebookEditor
    file_service: FileServiceProtocol | None
    python_execution_service: PythonExecutionService
    allow_python_blocks: bool
    allow_python_execution_persistence: bool
    _editor_lock: asyncio.Lock

    async def _resolve_notebook_id(
        self,
        notebook_id: str | None,
        run_context: RuntimeToolContextProtocol | None = None,
    ) -> tuple[str, bool, str | None]:
        """Resolve an omitted ``notebook_id`` against the chat session's linked notebooks.

        Long-args block tools occasionally drop a required leading parameter
        while the model fills in the large ``code`` payload. Every notebook
        mutation links its artifact back to the chat session, so an omitted
        ``notebook_id`` is recoverable: exactly one linked notebook resolves to
        it; none fails with recoverable guidance; several fails listing the
        choices (mutations never guess).

        Returns ``(resolved_id_or_empty, defaulted, error_or_None)``
        — on error the id is ``""``.
        """
        if notebook_id:
            return notebook_id, False, None

        notebooks: dict[str, str | None] = {}
        shared_store = self.get_shared_session_store(run_context)
        if shared_store is not None:
            notebooks = {
                descriptor.artifact_id: descriptor.title
                for descriptor in shared_store.list_artifact_descriptors(
                    artifact_type=ArtifactType.NOTEBOOK
                )
            }
        if not notebooks and self.chat_session_id:
            chat_service = (
                self.runtime_provider.get_chat_session_service()
                if self.runtime_provider is not None
                else None
            )
            if chat_service is not None:
                try:
                    artifacts = await chat_service.list_artifacts(str(self.chat_session_id))
                except Exception as exc:
                    self.logger.warning(
                        "Failed to list chat session artifacts for notebook_id resolution: %s",
                        exc,
                    )
                    artifacts = []
                for artifact in artifacts:
                    if artifact.artifact_type == ArtifactType.NOTEBOOK:
                        notebooks[str(artifact.artifact_id)] = artifact.title

        if not notebooks:
            return (
                "",
                True,
                (
                    "notebook_id is required: no notebook is linked to this chat session yet. "
                    "Create one with `create_notebook` and use its returned ID, or pass an "
                    "existing notebook's ID explicitly."
                ),
            )

        if len(notebooks) > 1:
            listed = "; ".join(
                f"{artifact_id} ('{title}')" if title else artifact_id
                for artifact_id, title in sorted(notebooks.items())
            )
            return (
                "",
                True,
                (
                    f"notebook_id is required: {len(notebooks)} notebooks are linked to this "
                    f"chat session ({listed}). Pass notebook_id explicitly to choose one."
                ),
            )

        resolved = next(iter(notebooks))
        return resolved, True, None

    async def _resolve_notebook_id_or_error(
        self,
        notebook_id: str | None,
        run_context: RuntimeToolContextProtocol | None,
        *,
        message: str,
        block_id: str | None = None,
        include_block: bool = False,
    ) -> tuple[str, bool, str | None]:
        """Resolve an omitted notebook id, returning a ready tool error result on failure."""
        resolved_notebook_id, defaulted, resolution_error = await self._resolve_notebook_id(
            notebook_id, run_context
        )
        if resolution_error is None:
            return resolved_notebook_id, defaulted, None
        result_kwargs: dict[str, Any] = {"block_id": block_id}
        if include_block:
            result_kwargs["block"] = None
        return (
            "",
            defaulted,
            self._create_result(
                success=False,
                result_class=NotebookBlockResult,
                notebook_id="",
                error=resolution_error,
                message=message,
                **result_kwargs,
            ),
        )

    async def _handle_operation(
        self,
        operation_name: str,
        project_id: str,
        notebook_id: str,
        operation_func,
        run_context: RuntimeToolContextProtocol | None = None,
    ):
        """Handle notebook operations with persistence and action context management."""
        try:
            self.logger.info(f"{operation_name} in notebook: {notebook_id} (project: {project_id})")
            async with self._editor_lock:
                await self.editor.load_notebook_from_file(project_id, notebook_id)
                result = await operation_func()
                await self.editor.save_notebook(project_id, notebook_id)
                actions = self.editor.take_actions()
                action_count = len(actions)

            # Update artifact session state (e.g. modifiedAt)
            if run_context:
                await self.link_artifact_to_session(
                    artifact_id=notebook_id,
                    artifact_type=ArtifactType.NOTEBOOK,
                    run_context=run_context,
                )

            # Actions were taken under the lock so concurrent operations on
            # the same toolkit cannot steal or lose each other's actions.
            self.logger.info(f"Actions taken from editor: {action_count} actions")
            for i, action in enumerate(actions):
                self.logger.info(
                    f"  Action {i}: {action.root.action_type if hasattr(action.root, 'action_type') else type(action.root).__name__}"
                )

            self.logger.info(f"Successfully {operation_name.lower()} in notebook: {notebook_id}")
            return result, actions, None
        except Exception as e:
            error_msg = f"Failed to {operation_name.lower()} in notebook {notebook_id}: {e!s}"
            self.logger.error(error_msg, exc_info=True)
            # Clear any pending actions on error
            with suppress(Exception):
                self.editor.take_actions()
            return None, None, error_msg

    async def _build_data_table_block(
        self,
        *,
        data_table_id: str,
        title: str | None = None,
        run_context: RuntimeToolContextProtocol | None = None,
        fallback_sql: str | None = None,
    ) -> NotebookBlock:
        data_table_id = await self.promote_data_table_to_project(data_table_id, run_context)
        descriptor = self.get_artifact_descriptor(data_table_id, run_context)
        final_sql = (
            descriptor.sql
            if descriptor and descriptor.artifact_type == ArtifactType.DATATABLE
            else None
        )

        file_service = self.get_file_service()
        if not file_service:
            raise ValueError(f"Data table '{data_table_id}' could not be resolved.")
        try:
            exists = await file_service.exists_by_id(
                project_id=self.project_id, file_id=data_table_id
            )
            if not exists:
                raise ValueError(f"File {data_table_id} not found.")
            data_table = await file_service.get_data_table_file(self.project_id, data_table_id)
            if data_table is None:
                raise ValueError("Data table descriptor is empty.")
        except Exception as e:
            raise ValueError(f"Data table '{data_table_id}' could not be resolved: {e!s}") from e
        if not final_sql:
            final_sql = fallback_sql or f"-- Data table reference: {data_table_id}"

        sql_block_data = SqlBlockData(
            code=final_sql,
            data_ref=DataRef(
                data_id=data_table_id,
                code=final_sql,
                language=CodeLanguage.SQL,
            ),
            is_executing=False,
            title=title,
        )
        sql_block = SqlBlock(
            id=str(uuid4()),
            type="sql",
            data=sql_block_data,
        )
        return NotebookBlock(sql_block)

    async def _attach_data_table_block(
        self,
        data_table_id: str,
        *,
        title: str | None = None,
        position: int | None = None,
        run_context: RuntimeToolContextProtocol | None = None,
        fallback_sql: str | None = None,
    ) -> tuple[NotebookBlock | None, bool]:
        """Attach a data table's SQL block unless the notebook already references it."""
        if data_table_id in collect_sql_data_table_ids(self.editor.get_notebook()):
            return None, False
        block = await self._build_data_table_block(
            data_table_id=data_table_id,
            title=title,
            run_context=run_context,
            fallback_sql=fallback_sql,
        )
        self.editor.add_block(block, position)
        return block, True

    async def _materialize_python_data_tables(
        self,
        *,
        code: str,
        run_context: RuntimeToolContextProtocol | None = None,
        insert_position: int | None = None,
    ) -> int:
        # Aliases resolve per notebook at execution; only durable table ids
        # (UUIDs) get data-table blocks materialized for them.
        referenced_data_table_ids = [
            name for name in extract_kontext_load_data_ids(code) if not is_kontext_data_alias(name)
        ]
        if not referenced_data_table_ids:
            return 0

        notebook = self.editor.get_notebook()
        existing_data_table_ids = collect_sql_data_table_ids(notebook)
        next_position = insert_position
        inserted_count = 0

        for data_table_id in referenced_data_table_ids:
            if data_table_id in existing_data_table_ids:
                continue
            _, attached = await self._attach_data_table_block(
                data_table_id,
                position=next_position,
                run_context=run_context,
            )
            if not attached:
                continue
            if next_position is not None:
                next_position += 1
            existing_data_table_ids.add(data_table_id)
            inserted_count += 1

        return inserted_count

    async def _resolve_managed_python_execution(
        self,
        *,
        execution_run_id: str,
        expected_target_type: PythonExecutionTargetType,
    ) -> tuple[str, list[CodeExecutionOutput], int]:
        execution_result = await self.python_execution_service.get_execution_result_async(
            project_id=self.project_id,
            run_id=execution_run_id,
        )
        resolved_code = execution_result.code
        if not resolved_code or not resolved_code.strip():
            raise ValueError(
                f"Managed Python execution run {execution_run_id} does not contain executable code."
            )

        actual_target_type = execution_result.python_result.target_type
        if actual_target_type != expected_target_type:
            if expected_target_type == PythonExecutionTargetType.SESSION:
                raise ValueError(
                    "Execution run "
                    f"{execution_run_id} is notebook-backed. Use `persist_python_execution_state` "
                    "for notebook block reruns."
                )
            raise ValueError(
                "Execution run "
                f"{execution_run_id} is session-scoped. Use `import_executed_python` "
                "for notebook authoring imports."
            )

        executed_at = (
            execution_result.execution_run.completed_at
            or execution_result.execution_run.started_at
            or execution_result.execution_run.created_at
        )
        return (
            resolved_code,
            list(execution_result.python_result.outputs),
            int(executed_at.timestamp() * 1000),
        )

    async def _prepare_chart_data_table(
        self, data_table_id: str
    ) -> tuple[DataRef | None, InlineData | None]:
        """Reference the data table by its durable file ID."""
        data_source = await self.editor.fetch_data_table(data_table_id)
        return DataRef(data_id=data_table_id), data_source

    async def _ensure_notebook_data_table(
        self,
        data_table_id: str,
        *,
        run_context: RuntimeToolContextProtocol | None = None,
        title: str | None = None,
        position: int | None = None,
    ) -> tuple[str, bool]:
        """Ensure a data table is attached to the notebook as a SQL block.

        Charts reference their data through a SQL block's ``data_ref.data_id``.
        Creating a chart for a data table that has not been attached yet used to
        fail with ``Data table <id> not found in notebook``. Mirror
        ``add_data_table`` / ``import_chart`` / Python data-table
        materialization by attaching the missing block automatically instead of
        forcing the caller to add the data table first.

        Args:
            data_table_id: Data table ID (durable file ID).
            run_context: runtime context for session-state resolution.
            title: Optional title for the auto-created SQL block.
            position: Optional insert position for the auto-created SQL block.

        Returns:
            tuple of (effective_data_table_id, inserted). ``inserted`` is True
            when a new SQL block was added at ``position``.

        Raises:
            ValueError: If the data table cannot be resolved or materialized.
        """
        _, inserted = await self._attach_data_table_block(
            data_table_id,
            title=title,
            position=position,
            run_context=run_context,
        )
        return data_table_id, inserted
