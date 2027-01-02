"""
Standardized contracts for multi-engine query execution.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from kontext.schema import DataColumn, DataTable, QueryEngineType

__all__ = [
    "QueryEngineRequest",
    "QueryEngineType",
    "QueryExecutionEngineProtocol",
    "WorkingTable",
]


@dataclass(frozen=True)
class WorkingTable:
    """A chat-session working table exposed inside the DuckDB session.

    Registered per execution as ``workspace.main.<name>`` so multi-step runs
    can join earlier results with project data without persisting state into
    the (reusable) query session.
    """

    name: str
    columns: list[DataColumn]
    rows: list[list[Any]]


@dataclass(frozen=True)
class QueryEngineRequest:
    """Canonical, type-safe session request handed to engine resolution.

    ``project_id`` is mandatory. ``target_connection_id`` routes a query to a
    native-pushdown connection; when it is ``None`` the request targets the
    chat's federated DuckDB session (lakehouse plus all federated sources).
    ``working_tables`` carry the current chat's working tables for DuckDB
    sessions.
    """

    project_id: str
    session_id: str | None = None
    target_connection_id: str | None = None
    user_id: str | None = None
    session_name: str | None = None
    shadow: bool = False
    working_tables: tuple[WorkingTable, ...] = ()


class QueryExecutionEngineProtocol(Protocol):
    """
    Protocol defining the interface for all query execution engines.
    """

    async def connect(self) -> None: ...

    async def execute_query(self, sql: str, params: dict[str, Any] | None = None) -> Any: ...

    async def fetch_data_table(
        self, sql: str, params: dict[str, Any] | None = None, max_rows: int = 1000
    ) -> DataTable: ...

    async def validate_sql(self, sql: str) -> tuple[bool, str | None]: ...

    async def dispose(self) -> None: ...
