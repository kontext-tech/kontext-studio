"""Build the committed synthetic banking test reference CSVs from local ASGS 2026 parquet files.

The ASGS parquet inputs are the openly licensed banksia mirror of ABS ASGS
Edition 4 (2026). The committed outputs contain only codes/names/hierarchy and
no geometry. The postcode crosswalk in this phase is an explicit deterministic
fixture pending a full ABS POA correspondence extract.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = Path(__file__).resolve().parent
DEFAULT_ERP = ROOT / "tools/docs-capture/fixtures/abs/au-sa3-erp-2025.csv"
GEO_EDITION = "ASGS_2026_ED4"

STATE_POSTCODE_RANGES: dict[str, list[tuple[int, int]]] = {
    "1": [(2000, 2599), (2619, 2898)],
    "2": [(3000, 3999)],
    "3": [(4000, 4999)],
    "4": [(5000, 5999)],
    "5": [(6000, 6797), (6800, 6999)],
    "6": [(7000, 7799)],
    "7": [(800, 899), (900, 999)],
    "8": [(2600, 2618), (2900, 2920)],
    "9": [(2899, 2899), (6798, 6799), (870, 872)],
}

STATE_NAMES = {
    "1": "New South Wales",
    "2": "Victoria",
    "3": "Queensland",
    "4": "South Australia",
    "5": "Western Australia",
    "6": "Tasmania",
    "7": "Northern Territory",
    "8": "Australian Capital Territory",
    "9": "Other Territories",
}


def read_asgs(parquet_dir: Path, level: str):
    connection = duckdb.connect()
    try:
        return connection.execute(
            "SELECT * FROM read_parquet(?)",
            [str(parquet_dir / level / "*.parquet")],
        ).fetchall(), [column[0] for column in connection.description]
    finally:
        connection.close()


def _write_rows(handle, columns: list[str], rows: list[list[object]]) -> None:
    writer = csv.writer(handle)
    writer.writerow(columns)
    writer.writerows(rows)


def write_csv(path: Path, columns: list[str], rows: list[list[object]]) -> None:
    if path.suffix == ".gz":
        with (
            path.open("wb") as raw,
            gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gzip_handle,
            io.TextIOWrapper(gzip_handle, newline="", encoding="utf-8") as handle,
        ):
            _write_rows(handle, columns, rows)
    else:
        with path.open("w", newline="", encoding="utf-8") as handle:
            _write_rows(handle, columns, rows)


def synthetic_postcode(sa1_code: str, state_code: str) -> str:
    ranges = STATE_POSTCODE_RANGES.get(state_code, [(2000, 2599)])
    total = sum(end - start + 1 for start, end in ranges)
    digest = hashlib.blake2b(f"postcode|{sa1_code}".encode(), digest_size=8).digest()
    offset = int.from_bytes(digest, "big") % total
    for start, end in ranges:
        span = end - start + 1
        if offset < span:
            return f"{start + offset:04d}"
        offset -= span
    raise AssertionError("unreachable")


def build_geo(out_dir: Path, source_dir: Path, erp_csv: Path) -> None:
    sa3_rows, sa3_cols = read_asgs(source_dir, "sa3")
    sa3_index = {name: index for index, name in enumerate(sa3_cols)}
    old_erp = {
        row["kv_id"]: int(row["erp_2025"])
        for row in csv.DictReader(erp_csv.open(encoding="utf-8"))
        if row.get("erp_2025")
    }

    geo_sa3: list[list[object]] = []
    for row in sorted(sa3_rows, key=lambda item: item[sa3_index["SA3_CODE_2026"]]):
        code = str(row[sa3_index["SA3_CODE_2026"]])
        state_code = str(row[sa3_index["STATE_CODE_2026"]])
        geo_sa3.append(
            [
                code,
                row[sa3_index["SA3_NAME_2026"]],
                state_code,
                row[sa3_index["STATE_NAME_2026"]] or STATE_NAMES[state_code],
                old_erp.get(code),
                2025 if code in old_erp else None,
                "ASGS_2021_ED3" if code in old_erp else None,
                GEO_EDITION,
            ]
        )
    write_csv(
        out_dir / "geo_sa3.csv",
        [
            "sa3_code",
            "sa3_name",
            "state_code",
            "state_name",
            "population_erp",
            "erp_year",
            "erp_source_edition",
            "geo_edition",
        ],
        geo_sa3,
    )

    sa2_rows, sa2_cols = read_asgs(source_dir, "sa2")
    sa2_index = {name: index for index, name in enumerate(sa2_cols)}
    geo_sa2 = [
        [
            str(row[sa2_index["SA2_CODE_2026"]]),
            row[sa2_index["SA2_NAME_2026"]],
            str(row[sa2_index["SA3_CODE_2026"]]),
            GEO_EDITION,
        ]
        for row in sorted(sa2_rows, key=lambda item: item[sa2_index["SA2_CODE_2026"]])
    ]
    write_csv(out_dir / "geo_sa2.csv", ["sa2_code", "sa2_name", "sa3_code", "geo_edition"], geo_sa2)

    sa1_rows, sa1_cols = read_asgs(source_dir, "sa1")
    sa1_index = {name: index for index, name in enumerate(sa1_cols)}
    geo_sa1: list[list[object]] = []
    postcodes: list[list[object]] = []
    for row in sorted(sa1_rows, key=lambda item: item[sa1_index["SA1_CODE_2026"]]):
        sa1_code = str(row[sa1_index["SA1_CODE_2026"]])
        state_code = str(row[sa1_index["STATE_CODE_2026"]])
        geo_sa1.append(
            [
                sa1_code,
                None,
                str(row[sa1_index["SA2_CODE_2026"]]),
                row[sa1_index["AREA_ALBERS_SQKM"]],
                None,
                GEO_EDITION,
            ]
        )
        postcodes.append(
            [
                synthetic_postcode(sa1_code, state_code),
                sa1_code,
                10000,
                "synthetic_fixture",
                GEO_EDITION,
            ]
        )
    write_csv(
        out_dir / "geo_sa1.csv",
        ["sa1_code", "sa1_name", "sa2_code", "area_sqkm", "population", "geo_edition"],
        geo_sa1,
    )
    write_csv(
        out_dir / "geo_postcode_sa1.csv.gz",
        ["postcode", "sa1_code", "ratio_bps", "quality_flag", "geo_edition"],
        postcodes,
    )

    # A small branch seed: one per state/territory, then extra branches up to 20.
    sa2_to_sa3 = {str(row[0]): str(row[2]) for row in geo_sa2}
    sa3_to_state = {str(row[0]): str(row[2]) for row in geo_sa3}
    sa3_to_name = {str(row[0]): str(row[1]) for row in geo_sa3}
    sa1_by_state: dict[str, list[list[object]]] = {}
    for sa1 in geo_sa1:
        sa3_code = sa2_to_sa3.get(str(sa1[2]))
        if sa3_code is None:
            continue
        state_code = sa3_to_state.get(sa3_code)
        if state_code is None:
            continue
        sa1_by_state.setdefault(state_code, []).append(sa1)

    selected: dict[str, list[list[object]]] = {
        state: [rows[0]] for state, rows in sa1_by_state.items() if rows
    }
    remaining = max(0, 20 - sum(len(rows) for rows in selected.values()))
    for round_index in range(1, 3):
        for state in sorted(sa1_by_state):
            if remaining <= 0:
                break
            rows = sa1_by_state[state]
            if round_index < len(rows):
                selected[state].append(rows[round_index])
                remaining -= 1
        if remaining <= 0:
            break

    branches: list[list[object]] = []
    for state in sorted(selected):
        for index, sa1 in enumerate(selected[state], start=1):
            sa3_code = str(sa2_to_sa3[str(sa1[2])])
            branches.append(
                [
                    f"BR-{len(branches) + 1:04d}",
                    f"{sa3_to_name[sa3_code]} Branch {index}",
                    state,
                    synthetic_postcode(str(sa1[0]), state),
                    sa3_code,
                    GEO_EDITION,
                ]
            )
    write_csv(
        out_dir / "branches.csv",
        ["branch_id", "branch_name", "state_code", "postcode", "sa3_code", "geo_edition"],
        branches,
    )


def build_product_seed(out_dir: Path) -> None:
    products = [
        (
            "PROD-TXN-01",
            "TXN01",
            "Everyday Transaction Account",
            "BANKING",
            "TRANS_AND_SAVINGS_ACCOUNTS",
            "TRANSACTION",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-SAV-01",
            "SAV01",
            "High Interest Savings Account",
            "BANKING",
            "TRANS_AND_SAVINGS_ACCOUNTS",
            "SAVINGS",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-TD-12",
            "TD12",
            "12 Month Term Deposit",
            "BANKING",
            "TERM_DEPOSITS",
            "TERM_DEPOSIT",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-CC-01",
            "CC01",
            "Low Rate Credit Card",
            "BANKING",
            "CRED_AND_CHRG_CARDS",
            "CREDIT_CARD",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-CC-02",
            "CC02",
            "Rewards Credit Card",
            "BANKING",
            "CRED_AND_CHRG_CARDS",
            "CREDIT_CARD",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-PL-01",
            "PL01",
            "Personal Loan",
            "BANKING",
            "PERS_LOANS",
            "UNSECURED_LOAN",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-HL-01",
            "HL01",
            "Owner Occupied Home Loan",
            "BANKING",
            "RESIDENTIAL_MORTGAGES",
            "HOME_LOAN",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-HL-02",
            "HL02",
            "Investment Home Loan",
            "BANKING",
            "RESIDENTIAL_MORTGAGES",
            "HOME_LOAN",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-BL-01",
            "BL01",
            "Business Loan",
            "BANKING",
            "BUSINESS_LOANS",
            "BUSINESS_LOAN",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-OD-01",
            "OD01",
            "Business Overdraft",
            "BANKING",
            "OVERDRAFTS",
            "OVERDRAFT",
            "Kontext Bank",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-INS-HOME",
            "INSHOME",
            "Home Insurance",
            "INSURANCE",
            "HOME",
            "HOME",
            "Kontext Insurance",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-INS-CONTENTS",
            "INSCONT",
            "Contents Insurance",
            "INSURANCE",
            "CONTENTS",
            "CONTENTS",
            "Kontext Insurance",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-INS-CAR",
            "INSCAR",
            "Comprehensive Car Insurance",
            "INSURANCE",
            "CAR",
            "CAR",
            "Kontext Insurance",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
        (
            "PROD-INS-LIFE",
            "INSLIFE",
            "Term Life Insurance",
            "INSURANCE",
            "LIFE",
            "LIFE",
            "Kontext Insurance",
            "AUD",
            "ACTIVE",
            "2020-01-01",
            None,
        ),
    ]
    write_csv(
        out_dir / "products.csv",
        [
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
        ],
        [list(row) for row in products],
    )

    rates = [
        (
            "RATE-TXN-01",
            "PROD-TXN-01",
            "STANDARD_VARIABLE",
            None,
            None,
            0,
            0,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-SAV-01",
            "PROD-SAV-01",
            "STANDARD_VARIABLE",
            None,
            None,
            425,
            425,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-TD-12",
            "PROD-TD-12",
            "FIXED",
            None,
            None,
            450,
            450,
            "2020-01-01",
            None,
            100000,
            None,
        ),
        (
            "RATE-CC-01-PUR",
            "PROD-CC-01",
            "PURCHASE",
            None,
            None,
            1999,
            1999,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-CC-01-CASH",
            "PROD-CC-01",
            "CASH_ADVANCE",
            None,
            None,
            2199,
            2199,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-CC-02-PUR",
            "PROD-CC-02",
            "PURCHASE",
            None,
            None,
            2099,
            2099,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-CC-02-CASH",
            "PROD-CC-02",
            "CASH_ADVANCE",
            None,
            None,
            2199,
            2199,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-PL-01",
            "PROD-PL-01",
            "STANDARD_VARIABLE",
            "PERSONAL",
            "PRINCIPAL_AND_INTEREST",
            899,
            999,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-HL-01",
            "PROD-HL-01",
            "STANDARD_VARIABLE",
            "OWNER_OCCUPIED",
            "PRINCIPAL_AND_INTEREST",
            599,
            649,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-HL-02",
            "PROD-HL-02",
            "STANDARD_VARIABLE",
            "INVESTMENT",
            "PRINCIPAL_AND_INTEREST",
            649,
            699,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-BL-01",
            "PROD-BL-01",
            "STANDARD_VARIABLE",
            "BUSINESS",
            "PRINCIPAL_AND_INTEREST",
            799,
            849,
            "2020-01-01",
            None,
            None,
            None,
        ),
        (
            "RATE-OD-01",
            "PROD-OD-01",
            "STANDARD_VARIABLE",
            "BUSINESS",
            None,
            1299,
            1299,
            "2020-01-01",
            None,
            None,
            None,
        ),
    ]
    write_csv(
        out_dir / "product_rates.csv",
        [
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
        ],
        [list(row) for row in rates],
    )

    fees = [
        (
            "FEE-CC-01-ANNUAL",
            "PROD-CC-01",
            "ANNUAL_FEE",
            "Annual card fee",
            "FIXED",
            0,
            None,
            "ANNUAL",
            "2020-01-01",
            None,
        ),
        (
            "FEE-CC-02-ANNUAL",
            "PROD-CC-02",
            "ANNUAL_FEE",
            "Annual card fee",
            "FIXED",
            12000,
            None,
            "ANNUAL",
            "2020-01-01",
            None,
        ),
        (
            "FEE-ACCOUNT-OVERDRAWN",
            "PROD-TXN-01",
            "OVERDRAWN_FEE",
            "Overdrawn account fee",
            "FIXED",
            1500,
            None,
            "PER_EVENT",
            "2020-01-01",
            None,
        ),
        (
            "FEE-LATE-PAYMENT",
            "PROD-CC-01",
            "LATE_PAYMENT_FEE",
            "Late payment fee",
            "FIXED",
            2000,
            None,
            "PER_EVENT",
            "2020-01-01",
            None,
        ),
        (
            "FEE-CASH-ADVANCE",
            "PROD-CC-02",
            "CASH_ADVANCE_FEE",
            "Cash advance fee",
            "RATE",
            None,
            200,
            "PER_EVENT",
            "2020-01-01",
            None,
        ),
    ]
    write_csv(
        out_dir / "product_fees.csv",
        [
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
        ],
        [list(row) for row in fees],
    )

    features = [
        ("PROD-TXN-01", "NPP_PAYID", "2020-01-01", "NPP PayID", True, None),
        ("PROD-TXN-01", "APPLE_PAY", "2020-01-01", "Apple Pay", True, None),
        ("PROD-SAV-01", "BONUS_INTEREST", "2020-01-01", "Bonus interest", True, None),
        ("PROD-HL-01", "OFFSET", "2020-01-01", "Offset account", True, None),
        ("PROD-HL-01", "REDRAW", "2020-01-01", "Redraw", True, None),
        ("PROD-HL-02", "OFFSET", "2020-01-01", "Offset account", True, None),
        ("PROD-CC-01", "ADDITIONAL_CARDS", "2020-01-01", "Additional cards", True, None),
        ("PROD-CC-02", "REWARDS", "2020-01-01", "Rewards program", True, None),
        ("PROD-INS-HOME", "HOME_EMERGENCY", "2020-01-01", "Home emergency cover", True, None),
    ]
    write_csv(
        out_dir / "product_features.csv",
        ["product_id", "feature_code", "effective_from", "name", "is_included", "effective_to"],
        [list(row) for row in features],
    )

    eligibility = [
        ("ELIG-01", "PROD-TXN-01", "MIN_AGE", "18", None),
        ("ELIG-02", "PROD-CC-01", "MIN_AGE", "18", "Australian resident"),
        ("ELIG-03", "PROD-HL-01", "RESIDENCY", "AUSTRALIAN_RESIDENT", None),
        ("ELIG-04", "PROD-BL-01", "BUSINESS_STATUS", "REGISTERED_ABN", None),
        ("ELIG-05", "PROD-OD-01", "BUSINESS_STATUS", "REGISTERED_ABN", "Subject to assessment"),
    ]
    write_csv(
        out_dir / "product_eligibility.csv",
        ["eligibility_id", "product_id", "eligibility_type", "value", "additional_info"],
        [list(row) for row in eligibility],
    )


def build_merchant_seed(out_dir: Path) -> None:
    merchants = [
        ("MER-0001", "Harbour Fresh Grocers", "5411", "GROCERIES", "Groceries", "AU"),
        ("MER-0002", "Southern Cross Supermarket", "5411", "GROCERIES", "Groceries", "AU"),
        ("MER-0003", "Blue Gum Cafe", "5812", "DINING", "Dining", "AU"),
        ("MER-0004", "Laneway Kitchen", "5812", "DINING", "Dining", "AU"),
        ("MER-0005", "Metro Rail", "4111", "TRANSPORT", "Transport", "AU"),
        ("MER-0006", "City Fuel", "5541", "TRANSPORT", "Transport", "AU"),
        ("MER-0007", "Spark Energy", "4900", "UTILITIES", "Utilities", "AU"),
        ("MER-0008", "Clearwater Utility", "4900", "UTILITIES", "Utilities", "AU"),
        ("MER-0009", "Connect Mobile", "4814", "UTILITIES", "Utilities", "AU"),
        ("MER-0010", "Streamly", "4899", "SUBSCRIPTIONS", "Subscriptions", "AU"),
        ("MER-0011", "Cloud Music", "5815", "SUBSCRIPTIONS", "Subscriptions", "AU"),
        ("MER-0012", "Garden Pharmacy", "5912", "HEALTH", "Health", "AU"),
        ("MER-0013", "Northside Medical", "8011", "HEALTH", "Health", "AU"),
        ("MER-0014", "PageTurner Books", "5942", "RETAIL", "Retail", "AU"),
        ("MER-0015", "Harbour Department Store", "5311", "RETAIL", "Retail", "AU"),
        ("MER-0016", "Everyday Electronics", "5732", "RETAIL", "Retail", "AU"),
        ("MER-0017", "BuildRight Hardware", "5200", "HOME", "Home", "AU"),
        ("MER-0018", "Riverside Rentals", "6513", "HOUSING", "Housing", "AU"),
        ("MER-0019", "City Parking", "7523", "TRANSPORT", "Transport", "AU"),
        ("MER-0020", "Sunny Travel", "4722", "TRAVEL", "Travel", "AU"),
        ("MER-0021", "Harbour Cinema", "7832", "ENTERTAINMENT", "Entertainment", "AU"),
        ("MER-0022", "Peak Fitness", "7997", "ENTERTAINMENT", "Entertainment", "AU"),
        ("MER-0023", "Little Learners", "8351", "EDUCATION", "Education", "AU"),
        ("MER-0024", "Coastal Insurance", "6300", "INSURANCE", "Insurance", "AU"),
        ("MER-0025", "AusTax Services", "8931", "PROFESSIONAL", "Professional", "AU"),
    ]
    write_csv(
        out_dir / "merchants.csv",
        ["merchant_id", "merchant_name", "mcc", "category_code", "category_name", "country_code"],
        [list(row) for row in merchants],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir",
        type=Path,
        required=True,
        help="Directory containing sa1/sa2/sa3 parquet folders",
    )
    parser.add_argument("--erp-csv", type=Path, default=DEFAULT_ERP, help="Existing SA3 ERP CSV")
    parser.add_argument(
        "--out-dir", type=Path, default=DEFAULT_OUT, help="Reference output directory"
    )
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    build_geo(args.out_dir, args.source_dir, args.erp_csv)
    build_product_seed(args.out_dir)
    build_merchant_seed(args.out_dir)
    print(f"Wrote reference extracts to {args.out_dir}")


if __name__ == "__main__":
    main()
