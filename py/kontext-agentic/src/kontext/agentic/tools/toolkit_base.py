"""Core toolkit: shared scope, service resolution, and result helpers."""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol, TypeVar

from pydantic import BaseModel

from kontext.agentic.core import Toolkit
from kontext.common.catalog.catalog_aliases import (
    DataSourceScope,
    resolve_data_source_scopes,
)
from kontext.common.protocols import (
    AIToolkitServiceProviderProtocol,
    ICatalogManagementServiceProtocol,
    IFileServiceProtocol,
    IProjectServiceProtocol,
    IQuerySessionServiceProtocol,
)

from ..utils.tool_result_utils import tool_result_to_str

if TYPE_CHECKING:
    from kontext.schema import ChatSessionModel, ProjectModel

    from ..core.context import AgentCreationContext

T = TypeVar("T", bound=BaseModel)


class _HasSuccess(Protocol):
    """Minimal contract shared by every generated tool-result model."""

    @property
    def success(self) -> bool: ...


@dataclass(frozen=True)
class ToolkitScope:
    """Shared construction scope for Kontext toolkits.

    Carries the per-chat/toolkit context that every toolkit takes; blueprints
    build it once from ``AgentCreationContext`` and pass it into each toolkit,
    instead of repeating identical kwargs per toolkit.
    """

    project: ProjectModel
    runtime_provider: AIToolkitServiceProviderProtocol | None = None
    session_id: str | None = None
    chat_session_id: str | None = None
    data_sources: tuple[DataSourceScope, ...] = ()

    @classmethod
    def from_context(cls, context: AgentCreationContext) -> ToolkitScope:
        """Build a scope from an ``AgentCreationContext``."""
        return cls(
            project=context.project,
            runtime_provider=context.runtime_provider,
            session_id=context.query_session_id,
            chat_session_id=context.session_id,
            data_sources=tuple(context.data_sources or ()),
        )


class ToolkitBase(Toolkit):
    """Shared service resolution and result helpers for Kontext toolkits."""

    def __init__(
        self,
        name: str,
        project: ProjectModel | None = None,
        runtime_provider: AIToolkitServiceProviderProtocol | None = None,
        session_id: str | None = None,
        chat_session_id: str | None = None,
        data_sources: Sequence[DataSourceScope] | None = None,
        scope: ToolkitScope | None = None,
        tools: list | None = None,
    ):
        """Initialize the Kontext toolkit.

        Args:
            name: Name of the toolkit
            project: The project model with full context
            runtime_provider: Optional runtime-provider override
            session_id: Optional query session ID
            chat_session_id: Optional chat session ID
            data_sources: Resolved project data source scopes
            scope: Optional `ToolkitScope` providing defaults for omitted args
            tools: List of tools to register
        """
        explicit_data_sources = data_sources is not None
        if scope is not None:
            project = project if project is not None else scope.project
            runtime_provider = (
                runtime_provider if runtime_provider is not None else scope.runtime_provider
            )
            session_id = session_id if session_id is not None else scope.session_id
            chat_session_id = (
                chat_session_id if chat_session_id is not None else scope.chat_session_id
            )
            if data_sources is None:
                data_sources = scope.data_sources
                explicit_data_sources = True

        if project is None:
            raise ValueError(f"{name} requires a project (directly or via scope)")

        super().__init__(
            name=name,
            tools=tools or [],
        )
        self.project = project
        self.project_id = project.id
        self.runtime_provider = runtime_provider
        self.session_id = session_id
        self.chat_session_id = chat_session_id
        self.data_sources: list[DataSourceScope] = list(data_sources or ())
        self._data_sources_loaded = explicit_data_sources

        self.logger = logging.getLogger(__name__)

        # Per-system memoization. A toolkit instance is materialized per agent
        # system (one per chat request), so caching chat-session hydration
        # avoids re-fetching the chat session on every tool invocation while it
        # stays correct for the lifetime of that request.
        self._query_session_hydration_attempted = False

    def _create_result(self, success: bool, result_class: type[BaseModel], **kwargs) -> str:
        """Create a standardized tool result string (JSON with side-loading).

        Args:
            success: Whether the operation succeeded
            result_class: The Pydantic model class for the result
            **kwargs: Additional fields for the result model
        """
        # Merge error into message if success is False
        if not success:
            error_val = kwargs.pop("error", None)
            msg = kwargs.get("message", "Operation failed")
            if error_val:
                kwargs["message"] = f"{msg}: {error_val}"

        res = result_class(success=success, **kwargs)
        return self._wrap_result(res)

    def get_file_service(self) -> IFileServiceProtocol | None:
        """Resolve the appropriate file service (local or client)."""
        service = self.runtime_provider.get_file_service() if self.runtime_provider else None
        return service

    def get_project_service(self) -> IProjectServiceProtocol | None:
        """Resolve the appropriate project service (local or client)."""
        return self.runtime_provider.get_project_service() if self.runtime_provider else None

    def get_query_session_service(self) -> IQuerySessionServiceProtocol | None:
        """Resolve the query session service."""
        service = (
            self.runtime_provider.get_query_session_service() if self.runtime_provider else None
        )
        return service

    def get_catalog_service(self) -> ICatalogManagementServiceProtocol | None:
        """Resolve the catalog management service when the runtime exposes one."""
        if self.runtime_provider is None:
            return None
        try:
            return self.runtime_provider.get_catalog_service()
        except NotImplementedError:
            return None

    async def ensure_data_sources(self) -> list[DataSourceScope]:
        """Return the project's data source scopes, resolving them if needed."""
        if self._data_sources_loaded:
            return self.data_sources
        self._data_sources_loaded = True
        catalog_service = self.get_catalog_service()
        if catalog_service is None:
            return self.data_sources
        try:
            connections = await catalog_service.list_connections()
        except Exception as exc:
            self.logger.warning("Failed to load data source scopes: %s", exc)
            return self.data_sources
        self.data_sources = resolve_data_source_scopes(connections)
        return self.data_sources

    async def get_chat_session(self) -> ChatSessionModel | None:
        """Load the active chat session when the toolkit is operating in chat scope."""
        if not self.runtime_provider or not self.chat_session_id:
            return None

        chat_session_service = self.runtime_provider.get_chat_session_service()
        if chat_session_service is None:
            self.logger.warning(
                "Chat session service is not available in this runtime; "
                "skipping query session hydration for session %s",
                self.chat_session_id,
            )
            return None

        try:
            return await chat_session_service.get_session(str(self.chat_session_id))
        except Exception as exc:
            self.logger.warning(
                "Failed to load chat session %s for toolkit hydration: %s",
                self.chat_session_id,
                exc,
            )
            return None

    async def hydrate_query_session_from_chat_session(self) -> None:
        """Adopt the owning chat session's query session when none is linked yet."""
        if self.session_id:
            return

        # The chat session is a per-run constant; resolve it at most once per
        # toolkit instance instead of on every tool call.
        if self._query_session_hydration_attempted:
            return
        self._query_session_hydration_attempted = True

        chat_session = await self.get_chat_session()
        if chat_session is None:
            return

        if not self.session_id and chat_session.query_session_id:
            self.session_id = str(chat_session.query_session_id)

    def _wrap_result(self, result: object) -> str:
        """Wrap tool result for response reporting."""
        return tool_result_to_str(result)

    @staticmethod
    def _parse_result_model(raw: str, result_class: type[T]) -> T:
        """Parse a single-item tool result JSON into its typed result model.

        Batch tools delegate to the single-item tools and rehydrate each
        JSON result into its schema model so the aggregate payload stays typed.
        """
        return result_class.model_validate(json.loads(raw))

    async def _collect_batch_items(
        self,
        item_ids: Sequence[str],
        *,
        fetch: Callable[[str], Awaitable[str]],
        parse_into: type[T],
        failure: Callable[[str, Exception], T],
    ) -> list[T]:
        """Batch-fetch ids through the single-item tool and rehydrate typed results.

        ``fetch`` must return the single-item tool's JSON result; any fetch or
        parse failure is appended as a per-item failure built by ``failure`` so
        one bad id cannot sink the whole batch.
        """
        collected: list[T] = []
        for item_id in item_ids:
            try:
                raw = await fetch(item_id)
                collected.append(self._parse_result_model(raw, parse_into))
            except Exception as exc:
                collected.append(failure(item_id, exc))
        return collected

    @staticmethod
    def _failed_count(items: Sequence[_HasSuccess]) -> int:
        """Number of per-item results that report ``success=False``."""
        return sum(1 for item in items if item.success is False)

    def format_as_table(
        self,
        data: list[dict[str, Any]] | list[BaseModel],
        fields: list[str] | None = None,
        format: str = "markdown",
        max_items: int | None = 50,
        max_cell_chars: int = 80,
    ) -> str:
        """Format a list of objects as a table (Markdown or CSV).

        Args:
            data: List of objects (dictionaries or Pydantic models)
            fields: List of fields to include. If None, all fields from the first item are used.
            format: Output format ('markdown' or 'csv')
            max_items: Maximum number of items to include (None for no cap)
            max_cell_chars: Maximum characters per cell (truncated with ...)

        Returns:
            Formatted string table
        """
        if not data:
            return ""

        # Normalize data to list of dicts
        items: list[dict[str, Any]] = []
        for i, item in enumerate(data):
            if max_items is not None and i >= max_items:
                break
            if isinstance(item, BaseModel):
                items.append(item.model_dump())
            else:
                items.append(item)

        if not items:
            return ""

        # Determine fields
        if not fields:
            fields = list(items[0].keys())

        def truncate(val: Any) -> str:
            s = str(val).replace("\n", " ").replace("\r", " ").strip()
            if len(s) > max_cell_chars:
                return s[:max_cell_chars].strip() + "..."
            return s

        if format == "csv":
            import csv
            import io

            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for item in items:
                writer.writerow({f: truncate(item.get(f, "")) for f in fields})
            result = output.getvalue().strip()
            if max_items is not None and len(data) > max_items:
                result += f"\n(truncated; showing {max_items} of {len(data)} items)"
            return result

        # Markdown format
        header = "| " + " | ".join(fields) + " |"
        separator = "| " + " | ".join(["---"] * len(fields)) + " |"
        rows = []
        for item in items:
            row = "| " + " | ".join([truncate(item.get(f, "")) for f in fields]) + " |"
            rows.append(row)

        result = "\n".join([header, separator, *rows])
        if max_items is not None and len(data) > max_items:
            result += f"\n\n*(Table truncated; showing {max_items} of {len(data)} items)*"
        return result
