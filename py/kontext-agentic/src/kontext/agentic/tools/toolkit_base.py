"""Core toolkit: shared scope, service resolution, and result helpers."""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol, TypeVar

from pydantic import BaseModel

from kontext.agentic.core import Toolkit
from kontext.common.protocols import (
    AIToolkitServiceProviderProtocol,
    IFileServiceProtocol,
    IProjectServiceProtocol,
    IQuerySessionServiceProtocol,
)
from kontext.common.query.session_compatibility import parse_query_engine_type
from kontext.schema import QueryEngineType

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
    instead of repeating eight identical kwargs per toolkit.
    """

    project: ProjectModel
    runtime_provider: AIToolkitServiceProviderProtocol | None = None
    session_id: str | None = None
    chat_session_id: str | None = None
    catalog_connection_id: str | None = None
    default_namespace: str | None = None
    default_entity_id: str | None = None
    engine_type: QueryEngineType | str | None = None

    @classmethod
    def from_context(cls, context: AgentCreationContext) -> ToolkitScope:
        """Build a scope from an ``AgentCreationContext``."""
        return cls(
            project=context.project,
            runtime_provider=context.runtime_provider,
            session_id=context.query_session_id,
            chat_session_id=context.session_id,
            catalog_connection_id=context.catalog_connection_id,
            default_namespace=context.default_namespace,
            default_entity_id=context.default_entity_id,
            engine_type=context.engine_type,
        )


class ToolkitBase(Toolkit):
    """Shared service resolution and result helpers for Kontext toolkits."""

    def _coerce_engine_type(
        self, engine_type: QueryEngineType | str | None
    ) -> QueryEngineType | None:
        """Normalize engine type values from enum, API payloads, or lowercase aliases."""
        if engine_type is None:
            return None

        if isinstance(engine_type, QueryEngineType):
            return engine_type
        return parse_query_engine_type(str(engine_type))

    def __init__(
        self,
        name: str,
        project: ProjectModel | None = None,
        runtime_provider: AIToolkitServiceProviderProtocol | None = None,
        session_id: str | None = None,
        chat_session_id: str | None = None,
        catalog_connection_id: str | None = None,
        default_namespace: str | None = None,
        default_entity_id: str | None = None,
        engine_type: QueryEngineType | str | None = None,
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
            engine_type: Optional engine type (sticky context)
            scope: Optional `ToolkitScope` providing defaults for omitted args
            tools: List of tools to register
        """
        if scope is not None:
            project = project if project is not None else scope.project
            runtime_provider = (
                runtime_provider if runtime_provider is not None else scope.runtime_provider
            )
            session_id = session_id if session_id is not None else scope.session_id
            chat_session_id = (
                chat_session_id if chat_session_id is not None else scope.chat_session_id
            )
            catalog_connection_id = (
                catalog_connection_id
                if catalog_connection_id is not None
                else scope.catalog_connection_id
            )
            default_namespace = (
                default_namespace if default_namespace is not None else scope.default_namespace
            )
            default_entity_id = (
                default_entity_id if default_entity_id is not None else scope.default_entity_id
            )
            engine_type = engine_type if engine_type is not None else scope.engine_type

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
        self.catalog_connection_id = catalog_connection_id
        self.default_namespace = default_namespace
        self.default_entity_id = default_entity_id

        # Cast to QueryEngineType if provided as string
        if isinstance(engine_type, str):
            resolved_engine_type = self._coerce_engine_type(engine_type)
            if resolved_engine_type is None:
                self.engine_type = QueryEngineType("DuckDB")
            else:
                self.engine_type = resolved_engine_type
        else:
            self.engine_type = engine_type

        self.logger = logging.getLogger(__name__)

        # Per-system memoization. A toolkit instance is materialized per agent
        # system (one per chat request), so caching scope hydration avoids
        # re-fetching the chat session on every tool invocation while it stays
        # correct for the lifetime of that request.
        self._scope_hydration_attempted = False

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

    async def get_chat_session(self) -> ChatSessionModel | None:
        """Load the active chat session when the toolkit is operating in chat scope."""
        if not self.runtime_provider or not self.chat_session_id:
            return None

        chat_session_service = self.runtime_provider.get_chat_session_service()
        if chat_session_service is None:
            return None

        try:
            return await chat_session_service.get_session(str(self.chat_session_id))
        except Exception as exc:
            self.logger.warning(
                "Failed to load chat session %s for toolkit scope hydration: %s",
                self.chat_session_id,
                exc,
            )
            return None

    async def hydrate_query_scope_from_chat_session(self) -> None:
        """Populate missing SQL/query scope from the owning chat session when available."""
        if (
            self.session_id
            and self.catalog_connection_id
            and self.default_namespace
            and self.default_entity_id
            and self.engine_type is not None
        ):
            return

        # The chat session is a per-run constant source of scope; resolve it at
        # most once per toolkit instance instead of on every tool call.
        if self._scope_hydration_attempted:
            return
        self._scope_hydration_attempted = True

        chat_session = await self.get_chat_session()
        if chat_session is None:
            return

        if not self.session_id and chat_session.query_session_id:
            self.session_id = str(chat_session.query_session_id)

        if not self.catalog_connection_id and chat_session.default_catalog_connection_id:
            self.catalog_connection_id = str(chat_session.default_catalog_connection_id)

        if not self.default_namespace and chat_session.default_namespace:
            self.default_namespace = chat_session.default_namespace

        if not self.default_entity_id and chat_session.default_entity_id:
            self.default_entity_id = str(chat_session.default_entity_id)

        if self.engine_type is None and chat_session.engine_type:
            resolved_engine_type = self._coerce_engine_type(chat_session.engine_type)
            if resolved_engine_type is None:
                self.logger.warning(
                    "Ignoring invalid engine_type '%s' on chat session %s",
                    chat_session.engine_type,
                    self.chat_session_id,
                )
            else:
                self.engine_type = resolved_engine_type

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
        max_items: int = 50,
        max_cell_chars: int = 80,
    ) -> str:
        """Format a list of objects as a table (Markdown or CSV).

        Args:
            data: List of objects (dictionaries or Pydantic models)
            fields: List of fields to include. If None, all fields from the first item are used.
            format: Output format ('markdown' or 'csv')
            max_items: Maximum number of items to include
            max_cell_chars: Maximum characters per cell (truncated with ...)

        Returns:
            Formatted string table
        """
        if not data:
            return ""

        # Normalize data to list of dicts
        items: list[dict[str, Any]] = []
        for i, item in enumerate(data):
            if i >= max_items:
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
            if len(data) > max_items:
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
        if len(data) > max_items:
            result += f"\n\n*(Table truncated; showing {max_items} of {len(data)} items)*"
        return result
