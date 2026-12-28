"""Project tools for retrieving project information from Kontext."""

import json

from kontext.agentic.core.tools import tool_meta
from kontext.common.protocols import AIToolkitServiceProviderProtocol
from kontext.schema import ProjectModel, ProjectResult

from ..utils.guid_validation import validate_guid, validate_guids
from .kontext_toolkit import KontextToolkit, ToolkitScope
from .notebook._inspection import (
    inspect_notebook_python_state as inspect_notebook_python_state_payload,
)


class ProjectTools(KontextToolkit):
    """Toolkit for retrieving project details by project ID."""

    def __init__(
        self,
        project: ProjectModel | None = None,
        runtime_provider: AIToolkitServiceProviderProtocol | None = None,
        scope: ToolkitScope | None = None,
    ) -> None:
        """Initialize the project toolkit."""
        super().__init__(
            name="ProjectTools",
            project=project,
            runtime_provider=runtime_provider,
            scope=scope,
            tools=[
                self.get_project,
                self.inspect_notebook_python_state,
                self.inspect_notebooks_python_state,
            ],
        )
        self.project_service = self.get_project_service()

    @tool_meta(ProjectResult)
    async def get_project(self) -> str:
        """Get project by ID.

        :return: JSON with project data
        """
        try:
            self.logger.info(f"Retrieving project: {self.project_id}")

            # Get project by ID
            if self.project_service:
                project = await self.project_service.get_project_async()
            else:
                project = self.project

            if not project:
                return self._wrap_result(
                    ProjectResult(
                        success=False, project=None, message=f"Project {self.project_id} not found"
                    )
                )

            result = ProjectResult(
                success=True,
                project=project,
                message=f"Successfully retrieved project '{project.project_name}' (code: {project.project_code})",
            )

            self.logger.info(f"Successfully retrieved project {self.project_id}")
            return self._wrap_result(result)

        except Exception as e:
            error_msg = f"Failed to retrieve project: {e!s}"
            self.logger.error(error_msg, exc_info=True)

            error_result = ProjectResult(
                success=False, project=None, message=f"Error retrieving project: {error_msg}"
            )
            return self._wrap_result(error_result)

    @tool_meta(display_name="Inspect Notebook Python State", emit_tool_call=True)
    @validate_guids("notebook_id")
    async def inspect_notebook_python_state(self, notebook_id: str) -> str:
        """Inspect the execution state of Python blocks in a notebook (read-only).

        :param notebook_id: Notebook ID.
        """
        payload = await self._inspect_one_notebook_python_state(notebook_id)
        return json.dumps(payload, ensure_ascii=True)

    @tool_meta(display_name="Inspect Notebooks Python State (Batch)", emit_tool_call=True)
    async def inspect_notebooks_python_state(self, notebook_ids: list[str]) -> str:
        """Inspect Python-block execution state across several notebooks in one call.

        :param notebook_ids: Notebook IDs to inspect.
        """
        payloads: list[dict[str, object]] = []
        for notebook_id in notebook_ids:
            try:
                validate_guid(notebook_id, "notebook_id")
            except ValueError as exc:
                payloads.append({"success": False, "notebookId": notebook_id, "error": str(exc)})
                continue
            payloads.append(await self._inspect_one_notebook_python_state(notebook_id))

        failed_count = sum(1 for payload in payloads if payload.get("success") is False)
        return json.dumps(
            {
                "success": bool(payloads) and failed_count == 0,
                "message": (f"Inspected {len(payloads)} notebook(s); {failed_count} failed."),
                "notebooksCount": len(payloads),
                "failedCount": failed_count,
                "notebooks": payloads,
            },
            ensure_ascii=True,
        )

    async def _inspect_one_notebook_python_state(self, notebook_id: str) -> dict[str, object]:
        """Build the read-only Python-block state payload for one notebook."""
        payload: dict[str, object] = {"success": False, "notebookId": notebook_id}
        file_service = self.get_file_service()
        if file_service is None:
            payload["error"] = "Notebook file service is not available in this runtime."
            return payload
        return await inspect_notebook_python_state_payload(
            file_service=file_service,
            project_id=self.project_id,
            notebook_id=notebook_id,
            logger=self.logger,
        )
