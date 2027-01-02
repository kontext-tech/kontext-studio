"""Catalog alias derivation and data-source scope resolution.

Every query session exposes the built-in lakehouse as the ``lakehouse``
catalog and each attached federated connection under a unique, SQL-safe alias
derived from its catalog/database name. Aliases are deterministic for a given
connection set and are re-derived at session init, so discovery always reports
the live values instead of relying on persisted state.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from kontext.common.catalog.connector_specs import (
    get_catalog_connector_spec,
    resolve_query_engine_type_for_connection,
)
from kontext.common.catalog.revision import compute_attached_catalog_revision
from kontext.schema import (
    CatalogConnection,
    CatalogExecutionMode,
    CatalogSourceKind,
    QueryEngineType,
)

LAKEHOUSE_CATALOG = "lakehouse"
WORKSPACE_CATALOG = "workspace"
MAX_CATALOG_ALIAS_LENGTH = 63

#: Names that cannot be used as a connection alias. ``lakehouse`` and
#: ``workspace`` are reserved for the built-in catalogs; the rest are DuckDB
#: system/main catalog names.
_RESERVED_CATALOG_ALIASES = frozenset(
    {
        LAKEHOUSE_CATALOG,
        WORKSPACE_CATALOG,
        "temp",
        "main",
        "system",
        "memory",
        "information_schema",
        "pg_catalog",
        "scratch",
    }
)


def normalize_catalog_alias(value: str | None) -> str | None:
    """Normalize *value* into a lowercase, SQL-safe identifier."""
    if not value:
        return None
    lowered = value.strip().lower()
    cleaned = "".join(
        ch if (ch.isascii() and (ch.isalnum() or ch == "_")) else "_" for ch in lowered
    )
    collapsed = re.sub(r"_+", "_", cleaned).strip("_")
    if not collapsed:
        return None
    if collapsed[0].isdigit():
        collapsed = f"c_{collapsed}"
    collapsed = collapsed[:MAX_CATALOG_ALIAS_LENGTH].rstrip("_")
    return collapsed or None


def _alias_source(connection: CatalogConnection) -> str | None:
    kind = connection.provider_kind
    config = connection.config
    if kind == CatalogSourceKind.ICEBERGINTERNAL:
        return LAKEHOUSE_CATALOG
    if kind == CatalogSourceKind.ORACLEEXTERNAL:
        return config.service_name or config.database_name
    if kind in (CatalogSourceKind.DUCKDBEXTERNAL, CatalogSourceKind.SQLITEEXTERNAL):
        if config.database_path:
            normalized_path = str(config.database_path).replace("\\", "/")
            return PurePosixPath(normalized_path).stem or normalized_path
        return None
    if config.database_name:
        return config.database_name
    return None


def derive_catalog_alias(connection: CatalogConnection) -> str:
    """Return the base (not yet de-duplicated) catalog alias for *connection*.

    An exposed ``catalog_alias`` is authoritative when present; otherwise the
    alias is derived from the connection configuration.
    """
    if connection.catalog_alias:
        normalized = normalize_catalog_alias(connection.catalog_alias)
        if normalized:
            return normalized
    source = _alias_source(connection) or connection.display_name or connection.provider_kind.value
    return (
        normalize_catalog_alias(source)
        or normalize_catalog_alias(connection.provider_kind.value)
        or "source"
    )


def resolve_catalog_aliases(connections: Sequence[CatalogConnection]) -> dict[str, str]:
    """Return ``connection_id -> unique catalog alias`` for the connection set.

    The internal lakehouse always owns the ``lakehouse`` alias. When several
    connections derive the same base alias, connections are ordered
    deterministically by connection id and later ones receive a short id
    suffix, so aliases never depend on list ordering.
    """
    candidates = [connection for connection in connections if connection.id]
    candidates.sort(
        key=lambda connection: (
            connection.provider_kind != CatalogSourceKind.ICEBERGINTERNAL,
            str(connection.id),
        )
    )
    claimed: set[str] = set()
    aliases: dict[str, str] = {}
    for connection in candidates:
        connection_id = str(connection.id)
        base = derive_catalog_alias(connection)
        is_lakehouse = connection.provider_kind == CatalogSourceKind.ICEBERGINTERNAL
        allowed_reserved = {LAKEHOUSE_CATALOG} if is_lakehouse else set()
        candidate = base
        if candidate in claimed or (
            candidate in _RESERVED_CATALOG_ALIASES and candidate not in allowed_reserved
        ):
            compact_id = connection_id.replace("-", "")
            for length in (4, 8, 12, len(compact_id)):
                # Trailing id characters disambiguate ids that share long
                # common prefixes (for example sequential or hand-written ids).
                suffix = compact_id[-length:]
                stem = base[: MAX_CATALOG_ALIAS_LENGTH - len(suffix) - 1].rstrip("_")
                candidate = f"{stem}_{suffix}"
                if candidate not in claimed and (
                    candidate not in _RESERVED_CATALOG_ALIASES or candidate in allowed_reserved
                ):
                    break
        claimed.add(candidate)
        aliases[connection_id] = candidate
    return aliases


def with_resolved_catalog_aliases(
    connections: Sequence[CatalogConnection],
) -> list[CatalogConnection]:
    """Return copies of *connections* carrying their unique resolved catalog alias."""
    aliases = resolve_catalog_aliases(connections)
    resolved: list[CatalogConnection] = []
    for connection in connections:
        alias = aliases.get(str(connection.id)) if connection.id else None
        resolved.append(
            connection.model_copy(update={"catalog_alias": alias}) if alias else connection
        )
    return resolved


@dataclass(frozen=True)
class DataSourceScope:
    """One project data source exposed to agents and query sessions."""

    connection_id: str
    alias: str
    display_name: str
    provider_kind: CatalogSourceKind
    execution_mode: CatalogExecutionMode | None
    engine_type: QueryEngineType
    is_federated: bool
    is_native_pushdown: bool
    is_ready: bool
    readiness_reason: str | None = None

    def qualified_name(self, namespace_name: str | None, entity_name: str) -> str:
        parts = [self.alias]
        if namespace_name:
            parts.append(namespace_name)
        parts.append(entity_name)
        return ".".join(parts)

    def describe_unavailable(self) -> str:
        reason = self.readiness_reason or "not ready"
        return f"'{self.alias}' ({self.display_name}) is not ready: {reason}"


def resolve_data_source_scopes(connections: Sequence[CatalogConnection]) -> list[DataSourceScope]:
    """Resolve aliases and execution properties for all enabled connections."""
    aliases = resolve_catalog_aliases(connections)
    scopes: list[DataSourceScope] = []
    for connection in connections:
        if not connection.id or not connection.enabled:
            continue
        spec = get_catalog_connector_spec(connection.provider_kind)
        execution_mode = connection.execution_mode or (
            spec.execution_modes[0] if spec.execution_modes else None
        )
        is_federated = spec.supports_duckdb_federation
        scopes.append(
            DataSourceScope(
                connection_id=str(connection.id),
                alias=aliases[str(connection.id)],
                display_name=connection.display_name,
                provider_kind=connection.provider_kind,
                execution_mode=execution_mode,
                engine_type=resolve_query_engine_type_for_connection(connection),
                is_federated=is_federated,
                is_native_pushdown=not is_federated,
                is_ready=bool(connection.is_query_ready),
                readiness_reason=connection.readiness_reason,
            )
        )
    scopes.sort(key=lambda scope: (scope.alias != LAKEHOUSE_CATALOG, scope.alias))
    return scopes


def attached_catalog_connections(
    connections: Sequence[CatalogConnection],
) -> list[CatalogConnection]:
    """Return the enabled, ready, DuckDB-federated connections attached to a session."""
    connections_by_id = {
        str(connection.id): connection for connection in connections if connection.id
    }
    scopes = resolve_data_source_scopes(connections)
    return [
        connections_by_id[scope.connection_id]
        for scope in scopes
        if scope.is_federated and scope.is_ready
    ]


def composite_catalog_revision(connections: Sequence[CatalogConnection]) -> str | None:
    """Return the composite catalog revision for the attached connection set."""
    return compute_attached_catalog_revision(
        (str(connection.id), connection.catalog_revision)
        for connection in attached_catalog_connections(connections)
    )


def format_data_source_line(scope: DataSourceScope) -> str:
    """Render one data source for agent-facing context summaries."""
    if scope.alias == LAKEHOUSE_CATALOG:
        kind = "lakehouse"
    elif scope.is_native_pushdown:
        kind = f"native pushdown, {scope.engine_type.value} dialect"
    else:
        kind = "federated DuckDB"
    status = "" if scope.is_ready else f", unavailable ({scope.readiness_reason or 'not ready'})"
    return f"- `{scope.alias}` — {scope.display_name} ({kind}{status})"


def resolve_data_source_reference(
    scopes: Sequence[DataSourceScope], reference: str
) -> DataSourceScope:
    """Resolve a user/agent-supplied data source reference to one scope.

    Matches the catalog alias, display name (case-insensitive), or connection
    id. Raises a ``ValueError`` listing the available sources when unknown or
    when the matched source is not ready.
    """
    needle = reference.strip()
    lowered = needle.lower()
    match = next(
        (
            scope
            for scope in scopes
            if scope.alias.lower() == lowered
            or scope.display_name.lower() == lowered
            or scope.connection_id == needle
        ),
        None,
    )
    if match is None:
        available = ", ".join(f"{scope.alias} ({scope.display_name})" for scope in scopes)
        raise ValueError(
            f"Unknown data source '{reference}'. Available data sources: {available or 'none'}."
        )
    if not match.is_ready:
        raise ValueError(match.describe_unavailable())
    return match
