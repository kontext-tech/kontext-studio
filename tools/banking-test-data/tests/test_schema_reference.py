from __future__ import annotations

import duckdb
from banking_test_data.reference import EXPECTED_COUNTS, load_reference
from banking_test_data.schema import SCHEMA_VERSION, apply_schema, table_names


def test_schema_applies_and_reference_loads() -> None:
    connection = duckdb.connect()
    apply_schema(connection)
    tables = table_names(connection)
    assert "account" in tables
    assert "transaction" in tables
    assert "loan_repayment_allocation" in tables
    assert "application" in tables
    assert "hardship_arrangement" in tables
    assert "insurance_claim" in tables
    assert "complaint" in tables
    assert "consent_account" in tables
    assert "instalment_plan" in tables
    assert len(tables) == 70
    assert SCHEMA_VERSION == "1.0.0"

    summary = load_reference(connection)
    assert summary.geography_edition == "ASGS_2026_ED4"
    for table, expected in EXPECTED_COUNTS.items():
        assert summary.counts[table] == expected
        assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == expected
    assert summary.erp_rows > 300
    assert connection.execute("SELECT COUNT(DISTINCT geo_edition) FROM geo_sa3").fetchone()[0] == 1
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM geo_sa2 g LEFT JOIN geo_sa3 p USING (sa3_code) WHERE p.sa3_code IS NULL"
        ).fetchone()[0]
        == 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM geo_sa1 g LEFT JOIN geo_sa2 p USING (sa2_code) WHERE p.sa2_code IS NULL"
        ).fetchone()[0]
        == 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM geo_postcode_sa1 g LEFT JOIN geo_sa1 p USING (sa1_code) WHERE p.sa1_code IS NULL"
        ).fetchone()[0]
        == 0
    )
    assert (
        connection.execute(
            "SELECT COUNT(*) FROM product_rate r LEFT JOIN product p USING (product_id) WHERE p.product_id IS NULL"
        ).fetchone()[0]
        == 0
    )
