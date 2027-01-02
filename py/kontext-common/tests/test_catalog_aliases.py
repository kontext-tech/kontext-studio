"""Tests for catalog alias derivation and data source scope resolution."""

from __future__ import annotations

import pytest

from kontext.common.catalog.catalog_aliases import (
    LAKEHOUSE_CATALOG,
    DataSourceScope,
    composite_catalog_revision,
    derive_catalog_alias,
    normalize_catalog_alias,
    resolve_catalog_aliases,
    resolve_data_source_reference,
    resolve_data_source_scopes,
    with_resolved_catalog_aliases,
)
from kontext.schema import (
    CatalogConnection,
    CatalogConnectionCapabilities,
    CatalogConnectionConfig,
    CatalogConnectionKind,
    CatalogExecutionMode,
    CatalogSourceKind,
    QueryEngineType,
)


def _connection(
    connection_id: str,
    *,
    provider_kind: CatalogSourceKind,
    connection_kind: CatalogConnectionKind = CatalogConnectionKind.EXTERNAL,
    display_name: str = "Source",
    config: CatalogConnectionConfig | None = None,
    enabled: bool = True,
    is_query_ready: bool = True,
    catalog_revision: str | None = None,
    catalog_alias: str | None = None,
) -> CatalogConnection:
    return CatalogConnection.model_construct(
        id=connection_id,
        provider_kind=provider_kind,
        connection_kind=connection_kind,
        display_name=display_name,
        enabled=enabled,
        is_query_ready=is_query_ready,
        catalog_revision=catalog_revision,
        catalog_alias=catalog_alias,
        execution_mode=CatalogExecutionMode.DUCKDBFEDERATED,
        config=config or CatalogConnectionConfig(),
        capabilities=CatalogConnectionCapabilities(),
    )


def test_normalize_catalog_alias_produces_sql_safe_identifiers() -> None:
    assert normalize_catalog_alias("Sales DB") == "sales_db"
    assert normalize_catalog_alias("  my--db!! ") == "my_db"
    assert normalize_catalog_alias("123data") == "c_123data"
    assert normalize_catalog_alias("!!!") is None
    assert normalize_catalog_alias(None) is None
    assert len(normalize_catalog_alias("x" * 100) or "") <= 63


def test_derive_catalog_alias_uses_catalog_names_by_provider() -> None:
    lakehouse = _connection(
        "00000000-0000-0000-0000-000000000001",
        provider_kind=CatalogSourceKind.ICEBERGINTERNAL,
        connection_kind=CatalogConnectionKind.INTERNAL,
        display_name="Default Lakehouse",
    )
    postgres = _connection(
        "00000000-0000-0000-0000-000000000002",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        display_name="Prod Postgres",
        config=CatalogConnectionConfig(database_name="Sales DB"),
    )
    oracle = _connection(
        "00000000-0000-0000-0000-000000000003",
        provider_kind=CatalogSourceKind.ORACLEEXTERNAL,
        display_name="Oracle",
        config=CatalogConnectionConfig(service_name="FINANCE", database_name="ignored"),
    )
    duckdb = _connection(
        "00000000-0000-0000-0000-000000000004",
        provider_kind=CatalogSourceKind.DUCKDBEXTERNAL,
        display_name="Local DuckDB",
        config=CatalogConnectionConfig(database_path="/tmp/exports/warehouse.duckdb"),
    )

    assert derive_catalog_alias(lakehouse) == LAKEHOUSE_CATALOG
    assert derive_catalog_alias(postgres) == "sales_db"
    assert derive_catalog_alias(oracle) == "finance"
    assert derive_catalog_alias(duckdb) == "warehouse"


def test_resolve_catalog_aliases_deduplicates_deterministically() -> None:
    first = _connection(
        "00000000-0000-0000-0000-0000000000aa",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        config=CatalogConnectionConfig(database_name="analytics"),
    )
    second = _connection(
        "00000000-0000-0000-0000-0000000000bb",
        provider_kind=CatalogSourceKind.MYSQLEXTERNAL,
        config=CatalogConnectionConfig(database_name="analytics"),
    )
    external_lakehouse_named = _connection(
        "00000000-0000-0000-0000-0000000000cc",
        provider_kind=CatalogSourceKind.SQLITEEXTERNAL,
        config=CatalogConnectionConfig(database_path="/tmp/lakehouse.db"),
    )

    aliases = resolve_catalog_aliases([second, external_lakehouse_named, first])

    assert aliases[first.id or ""] == "analytics"
    assert aliases[second.id or ""] == "analytics_00bb"
    assert aliases[external_lakehouse_named.id or ""] == "lakehouse_00cc"


def test_resolve_data_source_scopes_classifies_federated_and_native() -> None:
    lakehouse = _connection(
        "00000000-0000-0000-0000-000000000001",
        provider_kind=CatalogSourceKind.ICEBERGINTERNAL,
        connection_kind=CatalogConnectionKind.INTERNAL,
    )
    postgres = _connection(
        "00000000-0000-0000-0000-000000000002",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        config=CatalogConnectionConfig(database_name="analytics"),
    )
    oracle = _connection(
        "00000000-0000-0000-0000-000000000003",
        provider_kind=CatalogSourceKind.ORACLEEXTERNAL,
        config=CatalogConnectionConfig(service_name="finance"),
    )
    disabled = _connection(
        "00000000-0000-0000-0000-000000000004",
        provider_kind=CatalogSourceKind.MYSQLEXTERNAL,
        config=CatalogConnectionConfig(database_name="legacy"),
        enabled=False,
    )

    scopes = resolve_data_source_scopes([postgres, lakehouse, oracle, disabled])
    by_alias = {scope.alias: scope for scope in scopes}

    assert list(by_alias) == ["lakehouse", "analytics", "finance"]
    assert by_alias["lakehouse"].is_federated is True
    assert by_alias["analytics"].is_native_pushdown is False
    assert by_alias["finance"].is_native_pushdown is True
    assert by_alias["finance"].engine_type == QueryEngineType.ORACLE
    assert by_alias["analytics"].qualified_name("public", "orders") == "analytics.public.orders"


def test_resolve_data_source_reference_matches_alias_display_and_id() -> None:
    scope = DataSourceScope(
        connection_id="00000000-0000-0000-0000-000000000010",
        alias="warehouse",
        display_name="SQL Server Warehouse",
        provider_kind=CatalogSourceKind.SQLSERVEREXTERNAL,
        execution_mode=CatalogExecutionMode.NATIVEPUSHDOWN,
        engine_type=QueryEngineType.SQLSERVER,
        is_federated=False,
        is_native_pushdown=True,
        is_ready=True,
    )

    assert resolve_data_source_reference([scope], "warehouse") is scope
    assert resolve_data_source_reference([scope], "sql server warehouse") is scope
    assert resolve_data_source_reference([scope], scope.connection_id) is scope

    with pytest.raises(ValueError, match="Available data sources: warehouse"):
        resolve_data_source_reference([scope], "missing")


def test_resolve_data_source_reference_rejects_unready_source() -> None:
    scope = DataSourceScope(
        connection_id="00000000-0000-0000-0000-000000000011",
        alias="syncing",
        display_name="Syncing Postgres",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        execution_mode=CatalogExecutionMode.DUCKDBFEDERATED,
        engine_type=QueryEngineType("DuckDB"),
        is_federated=True,
        is_native_pushdown=False,
        is_ready=False,
        readiness_reason="running",
    )

    with pytest.raises(ValueError, match="is not ready: running"):
        resolve_data_source_reference([scope], "syncing")


def test_composite_catalog_revision_changes_with_attached_sources() -> None:
    lakehouse = _connection(
        "00000000-0000-0000-0000-000000000001",
        provider_kind=CatalogSourceKind.ICEBERGINTERNAL,
        connection_kind=CatalogConnectionKind.INTERNAL,
        catalog_revision="rev-lake",
    )
    postgres = _connection(
        "00000000-0000-0000-0000-000000000002",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        catalog_revision="rev-a",
    )
    oracle_native = _connection(
        "00000000-0000-0000-0000-000000000003",
        provider_kind=CatalogSourceKind.ORACLEEXTERNAL,
        catalog_revision="rev-oracle",
    )

    base = composite_catalog_revision([lakehouse, postgres, oracle_native])
    updated_postgres = postgres.model_copy(update={"catalog_revision": "rev-b"})
    changed = composite_catalog_revision([lakehouse, updated_postgres, oracle_native])

    assert base is not None
    assert updated_postgres.catalog_revision == "rev-b"
    assert changed != base
    # Native pushdown sources are not attached to the DuckDB session.
    assert composite_catalog_revision([lakehouse, oracle_native]) == composite_catalog_revision(
        [lakehouse]
    )


def test_derive_catalog_alias_prefers_exposed_catalog_alias() -> None:
    connection = _connection(
        "00000000-0000-0000-0000-000000000020",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        display_name="Prod Postgres",
        config=CatalogConnectionConfig(database_name="Sales DB"),
        catalog_alias="Banking",
    )

    assert derive_catalog_alias(connection) == "banking"


def test_with_resolved_catalog_aliases_assigns_unique_aliases_without_mutating_inputs() -> None:
    first = _connection(
        "00000000-0000-0000-0000-0000000000aa",
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        config=CatalogConnectionConfig(database_name="analytics"),
    )
    second = _connection(
        "00000000-0000-0000-0000-0000000000bb",
        provider_kind=CatalogSourceKind.MYSQLEXTERNAL,
        config=CatalogConnectionConfig(database_name="analytics"),
    )

    resolved = with_resolved_catalog_aliases([second, first])

    by_id = {connection.id: connection.catalog_alias for connection in resolved}
    assert by_id[first.id] == "analytics"
    assert by_id[second.id] == "analytics_00bb"
    assert first.catalog_alias is None
    assert second.catalog_alias is None
