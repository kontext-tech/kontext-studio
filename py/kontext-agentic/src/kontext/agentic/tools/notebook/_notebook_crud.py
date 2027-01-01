"""Notebook-level CRUD tools for NotebookTools."""

import os
from uuid import uuid4

from kontext.agentic.core import RuntimeToolContext
from kontext.agentic.core.tools import (
    creates_artifact,
    reads_artifact,
    tool_meta,
    updates_artifact,
)
from kontext.agentic.utils.guid_validation import validate_guids
from kontext.file.notebook.editor import NotebookEditor
from kontext.schema import (
    ArtifactType,
    ChartSpec,
    CodeBlockData,
    DelimiterBlockData,
    FileModel,
    HeaderBlockData,
    ImageBlockData,
    ListBlockData,
    MermaidBlockData,
    NotebookBatchResult,
    NotebookBlockType,
    NotebookDocumentMetadata,
    NotebookListResult,
    NotebookMutationResult,
    NotebookResult,
    ParagraphBlockData,
    QuoteBlockData,
    SqlBlockData,
    TableBlockData,
)

from ._core import NotebookCoreMixin


def _coerce_notebook_metadata(metadata: object) -> NotebookDocumentMetadata | None:
    """Accept a typed metadata model or the raw dict the tool runtime passes through."""
    if metadata is None or isinstance(metadata, NotebookDocumentMetadata):
        return metadata
    if isinstance(metadata, dict):
        return NotebookDocumentMetadata.model_validate(metadata)
    raise ValueError("metadata must be a notebook metadata object")


# Block type -> data model. `edit_block` is intentionally generic at the tool
# boundary; validating against the existing block's type keeps an ambiguous
# payload (for example, a code object for an SQL block) from corrupting it.
BlockDataModel = (
    ParagraphBlockData
    | HeaderBlockData
    | ListBlockData
    | CodeBlockData
    | QuoteBlockData
    | TableBlockData
    | DelimiterBlockData
    | ImageBlockData
    | SqlBlockData
    | MermaidBlockData
    | ChartSpec
)

_BLOCK_DATA_MODELS: dict[NotebookBlockType, type[BlockDataModel]] = {
    NotebookBlockType.PARAGRAPH: ParagraphBlockData,
    NotebookBlockType.HEADER: HeaderBlockData,
    NotebookBlockType.LIST: ListBlockData,
    NotebookBlockType.CODE: CodeBlockData,
    NotebookBlockType.QUOTE: QuoteBlockData,
    NotebookBlockType.TABLE: TableBlockData,
    NotebookBlockType.DELIMITER: DelimiterBlockData,
    NotebookBlockType.IMAGE: ImageBlockData,
    NotebookBlockType.SQL: SqlBlockData,
    NotebookBlockType.MERMAID: MermaidBlockData,
    NotebookBlockType.CHART: ChartSpec,
}


class NotebookCrudMixin(NotebookCoreMixin):
    @reads_artifact(NotebookResult, artifact_type=ArtifactType.NOTEBOOK)
    @validate_guids("notebook_id")
    async def get_notebook(self, notebook_id: str) -> str:
        """Retrieve notebook by ID.

        Returns the full notebook document including block payloads; prefer
        ``get_notebook_outline`` for structure or ``inspect_notebook_python_state``
        for execution state when full block contents are not needed.

        :param notebook_id: Notebook ID.
        """
        try:
            self.logger.info(f"Retrieving notebook: {notebook_id}")

            # Load the notebook from the resource using the pre-instantiated editor
            async with self._editor_lock:
                await self.editor.load_notebook_from_file(self.project_id, notebook_id)
                notebook = self.editor.get_notebook()

            result = NotebookResult(
                success=True,
                notebook_id=notebook_id,
                notebook=notebook,
                message=f"Successfully retrieved notebook '{notebook.title}'",
            )

            self.logger.info(f"Successfully retrieved notebook: {notebook.title}")
            return self._wrap_result(result)

        except Exception as e:
            error_msg = f"Failed to retrieve notebook {notebook_id}: {e!s}"
            self.logger.error(error_msg, exc_info=True)

            error_result = NotebookResult(
                success=False,
                notebook_id=notebook_id,
                notebook=None,
                message=f"Error retrieving notebook {notebook_id}: {e!s}",
            )
            return self._wrap_result(error_result)

    @tool_meta(NotebookBatchResult, display_name="Get Notebooks (Batch)", emit_tool_call=True)
    async def get_notebooks(self, notebook_ids: list[str]) -> str:
        """Retrieve several notebooks in one call.

        :param notebook_ids: Notebook IDs.
        """
        notebooks = await self._collect_batch_items(
            notebook_ids,
            fetch=self.get_notebook,
            parse_into=NotebookResult,
            failure=lambda notebook_id, exc: NotebookResult(
                success=False, notebook_id=notebook_id, notebook=None, message=str(exc)
            ),
        )
        failed_count = self._failed_count(notebooks)
        return self._wrap_result(
            NotebookBatchResult(
                success=bool(notebooks) and failed_count == 0,
                message=f"Retrieved {len(notebooks)} notebook(s); {failed_count} failed.",
                notebooks=notebooks,
                notebooks_count=len(notebooks),
                failed_count=failed_count,
            )
        )

    @creates_artifact(
        NotebookMutationResult, artifact_type=ArtifactType.NOTEBOOK, emit_tool_call=True
    )
    async def create_notebook(
        self,
        title: str = "Untitled Notebook",
        metadata: NotebookDocumentMetadata | None = None,
        run_context: RuntimeToolContext | None = None,
    ) -> str:
        """Create a new notebook.

        :param title: Notebook title.
        :param metadata: Optional metadata.
        :param run_context: runtime context.
        """
        try:
            # Try creating with the original title first
            self.logger.info(f"Creating notebook '{title}' in project: {self.project_id}")

            if not self.file_service:
                raise ValueError("File service is not available")

            # Create a new notebook using the editor
            editor = NotebookEditor(logger=self.logger)
            notebook = editor.create_notebook(title)
            metadata_model = _coerce_notebook_metadata(metadata)

            # Update metadata if provided
            if metadata_model is not None:
                editor.update_metadata(**metadata_model.model_dump(exclude_none=True))

            # Try to create the notebook as a resource with original title
            try:
                response = await self.file_service.create_notebook(
                    project_id=self.project_id, notebook=notebook, name=title
                )

                # Actions are now passed through the result
                actions = editor.take_actions()

                result = NotebookMutationResult(
                    success=True,
                    actions=actions,
                    notebook_id=response.file.id,
                    name=response.file.name,
                    message=f"Successfully created notebook '{title}'",
                )

                self.logger.info(f"Successfully created notebook: {response.file.id}")

                # Register artifact if we have a chat session
                await self.link_artifact_to_session(
                    artifact_id=response.file.id,
                    artifact_type=ArtifactType.NOTEBOOK,
                    title=response.file.name,
                    run_context=run_context,
                )

                return self._wrap_result(result)

            except Exception as naming_error:
                # If creation fails (likely due to naming conflict), retry with unique name
                self.logger.info(
                    f"Original title '{title}' failed, retrying with unique name. Error: {naming_error!s}"
                )

                unique_title = self._generate_unique_notebook_name(title)
                self.logger.info(f"Retrying notebook creation with unique title '{unique_title}'")

                # Update the notebook with the unique title
                notebook = editor.create_notebook(unique_title)

                # Update metadata if provided
                if metadata_model is not None:
                    editor.update_metadata(**metadata_model.model_dump(exclude_none=True))

                # Create the notebook as a resource with unique title
                response = await self.file_service.create_notebook(
                    project_id=self.project_id, notebook=notebook, name=unique_title
                )

                # Actions are now passed through the result
                actions = editor.take_actions()

                result = NotebookMutationResult(
                    success=True,
                    actions=actions,
                    notebook_id=response.file.id,
                    name=response.file.name,
                    message=f"Successfully created notebook '{unique_title}' (original title '{title}' was unavailable)",
                )

                self.logger.info(
                    f"Successfully created notebook with unique title: {response.file.id}"
                )

                # Register artifact if we have a chat session
                await self.link_artifact_to_session(
                    artifact_id=response.file.id,
                    artifact_type=ArtifactType.NOTEBOOK,
                    title=response.file.name,
                    run_context=run_context,
                )

                return self._wrap_result(result)

        except Exception as e:
            error_msg = f"Failed to create notebook: {e!s}"
            self.logger.error(error_msg, exc_info=True)

            error_result = NotebookMutationResult(
                success=False, message=f"Error creating notebook: {error_msg}"
            )
            return self._wrap_result(error_result)

    @updates_artifact(
        NotebookMutationResult, artifact_type=ArtifactType.NOTEBOOK, emit_tool_call=True
    )
    @validate_guids("notebook_id")
    async def update_notebook(
        self,
        notebook_id: str,
        title: str | None = None,
        metadata: NotebookDocumentMetadata | None = None,
        run_context: RuntimeToolContext | None = None,
    ) -> str:
        """Update notebook title/metadata.

        :param notebook_id: Notebook ID.
        :param title: Optional new title.
        :param metadata: Optional new metadata.
        :param run_context: runtime context.
        """
        try:
            self.logger.info(f"Updating notebook: {notebook_id}")

            # Load the current notebook
            async with self._editor_lock:
                await self.editor.load_notebook_from_file(self.project_id, notebook_id)
                current_notebook = self.editor.get_notebook()

                # Apply updates to title and/or metadata
                updated_title = title if title is not None else current_notebook.title
                metadata_model = _coerce_notebook_metadata(metadata)
                updated_metadata = (
                    metadata_model if metadata_model is not None else current_notebook.metadata
                )

                # Create updated notebook with only title/metadata changes
                updated_notebook = current_notebook.model_copy()
                updated_notebook.title = updated_title
                updated_notebook.metadata = updated_metadata

                # Update the editor's notebook and save
                self.editor.load_notebook(updated_notebook)
                await self.editor.save_notebook(
                    self.project_id, notebook_id, name=updated_title if title is not None else None
                )

                # Actions are now passed through the result
                actions = self.editor.take_actions()

            result = NotebookMutationResult(
                success=True,
                actions=actions,
                notebook_id=notebook_id,
                name=updated_title,
                message=f"Successfully updated notebook with title '{updated_title}'",
            )

            self.logger.info(f"Successfully updated notebook: {notebook_id}")

            # Update artifact if we have a chat session
            if title is not None:
                await self.link_artifact_to_session(
                    artifact_id=notebook_id,
                    artifact_type=ArtifactType.NOTEBOOK,
                    title=updated_title,
                    run_context=run_context,
                )

            return self._wrap_result(result)

        except Exception as e:
            error_msg = f"Failed to update notebook {notebook_id}: {e!s}"
            self.logger.error(error_msg, exc_info=True)

            error_result = NotebookMutationResult(
                success=False,
                notebook_id=notebook_id,
                message=f"Error updating notebook {notebook_id}: {error_msg}",
            )
            return self._wrap_result(error_result)

    @reads_artifact(NotebookListResult)
    async def list_notebooks(
        self, page_index: int = 1, page_size: int = 20, filter_string: str | None = None
    ) -> str:
        """List notebooks in project with pagination.

        Returns compact records (id, name, path, timestamps) capped at 20 per
        page; use ``get_notebook_outline`` or ``get_notebook`` for contents.

        :param page_index: Page number (1-indexed).
        :param page_size: Items per page (capped at 20).
        :param filter_string: Optional notebook name filter.
        """
        try:
            effective_page_size = max(1, min(page_size, 20))
            self.logger.info(
                f"Listing notebooks for project: {self.project_id} "
                f"(page {page_index}, size {effective_page_size})"
            )

            if not self.file_service:
                raise ValueError("File service is not available")

            # Get paginated notebooks for the project
            paginated_result = await self.file_service.get_notebooks(
                project_id=self.project_id,
                page_index=page_index,
                page_size=effective_page_size,
                filter_string=filter_string,
            )

            # Extract items from paginated result. Only the identity, path and
            # timestamps are useful to an agent; full FileModel records (uri,
            # owner, size, schema/stats) made this result >30KB for 50 items.
            notebooks = [
                FileModel.model_validate(
                    {
                        "id": item.id,
                        "name": item.name,
                        "path": item.path,
                        "projectId": item.project_id,
                        "fileType": item.file_type,
                        "dateCreated": item.date_created,
                        "dateModified": item.date_modified,
                        "isDeleted": item.is_deleted,
                    }
                )
                for item in paginated_result.items
            ]
            total_count = paginated_result.total_count

            result = NotebookListResult(
                success=True,
                notebooks=notebooks,
                message=(
                    f"Successfully retrieved {len(notebooks)} notebooks from {total_count} total "
                    f"(max {effective_page_size} per page)"
                ),
            )

            pages = (total_count + effective_page_size - 1) // effective_page_size
            self.logger.info(
                f"Successfully retrieved {len(notebooks)} notebooks (page {page_index} of {pages})"
            )
            return self._wrap_result(result)

        except Exception as e:
            error_msg = f"Failed to list notebooks: {e!s}"
            self.logger.error(error_msg, exc_info=True)

            error_result = NotebookListResult(
                success=False, notebooks=[], message=f"Error listing notebooks: {error_msg}"
            )
            return self._wrap_result(error_result)

    @creates_artifact(
        NotebookMutationResult, artifact_type=ArtifactType.NOTEBOOK, emit_tool_call=True
    )
    @validate_guids("notebook_id")
    async def duplicate_notebook(
        self,
        notebook_id: str,
        new_title: str | None = None,
        run_context: RuntimeToolContext | None = None,
    ) -> str:
        """Duplicate notebook.

        :param notebook_id: Source notebook ID.
        :param new_title: Optional new title.
        :param run_context: runtime context.
        """
        try:
            self.logger.info(f"Duplicating notebook: {notebook_id}")

            # Load the source notebook
            async with self._editor_lock:
                await self.editor.load_notebook_from_file(self.project_id, notebook_id)
                source_notebook = self.editor.get_notebook()

            # Determine the new title
            if new_title is None:
                new_title = f"Copy of {source_notebook.title}"

            # Check if the proposed name already exists and generate a unique name if needed
            final_title = self._generate_unique_notebook_name(new_title)

            # Create a complete copy of the source notebook
            new_notebook = source_notebook.model_copy(deep=True)

            # Update the title for the duplicate
            new_notebook.title = final_title

            # Generate a new ID for the duplicate (this will be set by the system when created)
            # The ID field will be auto-generated by the backend

            if not self.file_service:
                raise ValueError("File service is not available")

            # Create the new notebook as a resource
            response = await self.file_service.create_notebook(
                project_id=self.project_id, notebook=new_notebook, name=final_title
            )

            # Note: duplicate_notebook doesn't use editor, so no actions to set

            result = NotebookMutationResult(
                success=True,
                notebook_id=response.file.id,
                name=response.file.name,
                message=f"Successfully duplicated notebook '{source_notebook.title}' as '{final_title}'",
            )

            self.logger.info(f"Successfully duplicated notebook: {response.file.id}")

            # Register artifact if we have a chat session
            await self.link_artifact_to_session(
                artifact_id=response.file.id,
                artifact_type=ArtifactType.NOTEBOOK,
                title=response.file.name,
                run_context=run_context,
            )

            return self._wrap_result(result)

        except Exception as e:
            error_msg = f"Failed to duplicate notebook {notebook_id}: {e!s}"
            self.logger.error(error_msg, exc_info=True)

            error_result = NotebookMutationResult(
                success=False, message=f"Error duplicating notebook {notebook_id}: {error_msg}"
            )
            return self._wrap_result(error_result)

    def _generate_unique_notebook_name(self, base_name: str) -> str:
        """Generate unique notebook name with a short UID."""
        name, ext = os.path.splitext(base_name)
        short_id = str(uuid4())[:8]
        if ext:
            return f"{name}-{short_id}{ext}"
        return f"{name}-{short_id}"
