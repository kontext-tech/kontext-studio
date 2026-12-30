"""Load and validate committed synthetic banking test reference extracts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from duckdb import DuckDBPyConnection

from .db import fetch_scalar

REFERENCE_DIR = Path(__file__).resolve().parents[1] / "reference"

# Insertion order follows FK dependencies.
REFERENCE_TABLES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "geo_sa3",
        "geo_sa3.csv",
        (
            "sa3_code",
            "sa3_name",
            "state_code",
            "state_name",
            "population_erp",
            "erp_year",
            "erp_source_edition",
            "geo_edition",
        ),
    ),
    ("geo_sa2", "geo_sa2.csv", ("sa2_code", "sa2_name", "sa3_code", "geo_edition")),
    (
        "geo_sa1",
        "geo_sa1.csv",
        ("sa1_code", "sa1_name", "sa2_code", "area_sqkm", "population", "geo_edition"),
    ),
    (
        "geo_postcode_sa1",
        "geo_postcode_sa1.csv.gz",
        ("postcode", "sa1_code", "ratio_bps", "quality_flag", "geo_edition"),
    ),
    (
        "branch",
        "branches.csv",
        ("branch_id", "branch_name", "state_code", "postcode", "sa3_code", "geo_edition"),
    ),
    (
        "product",
        "products.csv",
        (
            "product_id",
            "product_code",
            "name",
            "domain",
            "category",
            "subcategory",
            "brand",
            "currency",
            "status",
            "launch_date",
            "discontinued_date",
        ),
    ),
    (
        "product_rate",
        "product_rates.csv",
        (
            "rate_id",
            "product_id",
            "rate_type",
            "loan_purpose",
            "repayment_type",
            "annual_rate_bps",
            "comparison_rate_bps",
            "effective_from",
            "effective_to",
            "tier_min_cents",
            "tier_max_cents",
        ),
    ),
    (
        "product_fee",
        "product_fees.csv",
        (
            "fee_id",
            "product_id",
            "fee_code",
            "name",
            "fee_type",
            "amount_cents",
            "rate_bps",
            "frequency",
            "effective_from",
            "effective_to",
        ),
    ),
    (
        "product_feature",
        "product_features.csv",
        ("product_id", "feature_code", "effective_from", "name", "is_included", "effective_to"),
    ),
    (
        "product_eligibility",
        "product_eligibility.csv",
        ("eligibility_id", "product_id", "eligibility_type", "value", "additional_info"),
    ),
    (
        "merchant",
        "merchants.csv",
        ("merchant_id", "merchant_name", "mcc", "category_code", "category_name", "country_code"),
    ),
)

EXPECTED_COUNTS = {
    "geo_sa3": 366,
    "geo_sa2": 2570,
    "geo_sa1": 63484,
    "geo_postcode_sa1": 63484,
    "branch": 20,
    "product": 14,
    "product_rate": 12,
    "product_fee": 5,
    "product_feature": 9,
    "product_eligibility": 5,
    "merchant": 25,
}


@dataclass(frozen=True)
class ReferenceSummary:
    counts: dict[str, int]
    geography_edition: str
    erp_rows: int


def load_reference(
    connection: DuckDBPyConnection, reference_dir: Path = REFERENCE_DIR
) -> ReferenceSummary:
    counts: dict[str, int] = {}
    for table, filename, columns in REFERENCE_TABLES:
        path = reference_dir / filename
        column_sql = ", ".join(columns)
        connection.execute(
            f"INSERT INTO {table} ({column_sql}) "
            f"SELECT {column_sql} FROM read_csv(?, header=true, all_varchar=true)",
            [str(path)],
        )
        count = int(fetch_scalar(connection, f"SELECT COUNT(*) FROM {table}"))
        counts[table] = count
        expected = EXPECTED_COUNTS.get(table)
        if expected is not None and count != expected:
            raise ValueError(f"{table}: expected {expected} rows, found {count}")
    _validate_reference(connection)
    edition = connection.execute("SELECT DISTINCT geo_edition FROM geo_sa3").fetchall()
    if len(edition) != 1:
        raise ValueError(f"geo_sa3 has multiple or no geography editions: {edition}")
    erp_rows = fetch_scalar(
        connection,
        "SELECT COUNT(*) FROM geo_sa3 WHERE population_erp IS NOT NULL",
    )
    return ReferenceSummary(
        counts=counts,
        geography_edition=str(edition[0][0]),
        erp_rows=int(erp_rows),
    )


def _validate_reference(connection: DuckDBPyConnection) -> None:
    checks = (
        (
            "geo_sa2 parent",
            "SELECT COUNT(*) FROM geo_sa2 g LEFT JOIN geo_sa3 p ON g.sa3_code = p.sa3_code WHERE p.sa3_code IS NULL",
        ),
        (
            "geo_sa1 parent",
            "SELECT COUNT(*) FROM geo_sa1 g LEFT JOIN geo_sa2 p ON g.sa2_code = p.sa2_code WHERE p.sa2_code IS NULL",
        ),
        (
            "postcode SA1 parent",
            "SELECT COUNT(*) FROM geo_postcode_sa1 g LEFT JOIN geo_sa1 p ON g.sa1_code = p.sa1_code WHERE p.sa1_code IS NULL",
        ),
        (
            "branch SA3 parent",
            "SELECT COUNT(*) FROM branch b LEFT JOIN geo_sa3 g ON b.sa3_code = g.sa3_code WHERE g.sa3_code IS NULL",
        ),
        (
            "product rate parent",
            "SELECT COUNT(*) FROM product_rate r LEFT JOIN product p ON r.product_id = p.product_id WHERE p.product_id IS NULL",
        ),
        (
            "product feature parent",
            "SELECT COUNT(*) FROM product_feature r LEFT JOIN product p ON r.product_id = p.product_id WHERE p.product_id IS NULL",
        ),
        (
            "product fee parent",
            "SELECT COUNT(*) FROM product_fee r LEFT JOIN product p ON r.product_id = p.product_id WHERE p.product_id IS NULL",
        ),
        (
            "product eligibility parent",
            "SELECT COUNT(*) FROM product_eligibility r LEFT JOIN product p ON r.product_id = p.product_id WHERE p.product_id IS NULL",
        ),
        (
            "mixed geography editions",
            "SELECT COUNT(*) FROM ("
            "SELECT geo_edition FROM geo_sa1 "
            "UNION ALL SELECT geo_edition FROM geo_sa2 "
            "UNION ALL SELECT geo_edition FROM geo_sa3 "
            "UNION ALL SELECT geo_edition FROM geo_postcode_sa1 "
            "UNION ALL SELECT geo_edition FROM branch"
            ") WHERE geo_edition <> 'ASGS_2026_ED4' OR geo_edition IS NULL",
        ),
        (
            "invalid SA1 postcode ratio",
            "SELECT COUNT(*) FROM geo_postcode_sa1 WHERE ratio_bps <= 0 OR ratio_bps > 10000",
        ),
    )
    for name, sql in checks:
        if int(fetch_scalar(connection, sql)) != 0:
            raise ValueError(f"reference validation failed: {name}")
