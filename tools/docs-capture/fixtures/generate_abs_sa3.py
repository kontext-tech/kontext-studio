"""Generate the SA3 population reference extract from the ABS workbook.

The extract is the upstream source for the synthetic banking test dataset's
`geo_sa3.population_erp` column, and its `kv_id` column is the 2021 SA3 code
the map topology joins on. The values are ABS estimated resident population
(ERP) at 30 June 2025, taken from Table 2 ("Estimated resident population,
Statistical Areas Level 3, Australia") of:

    Regional population, 2024-25 (ABS catalogue 3218.0, released 31 March 2026)
    https://www.abs.gov.au/statistics/people/population/regional-population/2024-25/32180DS0003_2001-25.xlsx

Download the workbook to a directory of its own, then run:

    uv run python tools/docs-capture/fixtures/generate_abs_sa3.py \
        /path/to/32180DS0003_2001-25.xlsx

The output CSV is committed. It is deterministic for a given workbook, and the
script fails if the SA3 codes do not line up one-for-one with the published
topology the app renders.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent / "abs"
OUT_FILE = OUT_DIR / "au-sa3-erp-2025.csv"
TOPOLOGY = ROOT / "data" / "publish" / "au-sa3.topojson.gz"

# Table 2 layout: zero-based column index and the year column we keep.
SA3_CODE_COLUMN = 6
SA3_NAME_COLUMN = 7
STATE_NAME_COLUMN = 1
ERP_YEAR = 2025
ERP_YEAR_COLUMN = 32  # 2001 starts at column 8, so 2025 is 8 + 24


def read_topology_ids(path: Path) -> list[str]:
    document = json.loads(gzip.decompress(path.read_bytes()))
    geometries = document["objects"]["sa3"]["geometries"]
    return [str(geometry["properties"]["kv_id"]) for geometry in geometries]


def read_erp_rows(workbook_path: Path) -> dict[str, dict[str, object]]:
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    sheet = workbook["Table 2"]
    header = next(sheet.iter_rows(min_row=5, max_row=5, values_only=True))
    if header[ERP_YEAR_COLUMN] != ERP_YEAR:
        raise SystemExit(
            f"Table 2 column {ERP_YEAR_COLUMN} is {header[ERP_YEAR_COLUMN]!r}, not {ERP_YEAR}."
        )

    rows: dict[str, dict[str, object]] = {}
    for row in sheet.iter_rows(min_row=7, values_only=True):
        code = row[SA3_CODE_COLUMN]
        if code is None:
            continue
        erp = row[ERP_YEAR_COLUMN]
        if not isinstance(erp, (int, float)):
            raise SystemExit(f"SA3 {code} has a non-numeric {ERP_YEAR} value: {erp!r}")
        rows[str(code)] = {
            "kv_id": str(code),
            "kv_name": row[SA3_NAME_COLUMN],
            "state_name": row[STATE_NAME_COLUMN],
            "erp_2025": int(erp),
        }
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path, help="ABS 32180DS0003_2001-25.xlsx")
    parser.add_argument(
        "--topology",
        type=Path,
        default=TOPOLOGY,
        help="Published SA3 topology used to validate kv_id coverage.",
    )
    args = parser.parse_args()

    rows = read_erp_rows(args.workbook)
    expected = read_topology_ids(args.topology)

    missing = [code for code in expected if code not in rows]
    unexpected = [code for code in rows if code not in set(expected)]
    if missing or unexpected:
        raise SystemExit(
            "SA3 codes do not match the published topology.\n"
            f"  missing from ABS table: {missing}\n"
            f"  not in topology: {unexpected}"
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUT_FILE.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["kv_id", "kv_name", "state_name", "erp_2025"])
        for code in sorted(rows):
            row = rows[code]
            writer.writerow([row["kv_id"], row["kv_name"], row["state_name"], row["erp_2025"]])

    total = sum(int(row["erp_2025"]) for row in rows.values())
    print(f"Wrote {len(rows)} SA3 rows to {OUT_FILE.relative_to(ROOT)} (ERP total {total:,}).")


if __name__ == "__main__":
    main()
