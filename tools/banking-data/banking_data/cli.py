"""Command-line entry points for the banking reference dataset tooling."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import duckdb

from .calibration import CALIBRATION_DIR, load_calibration
from .reference import REFERENCE_DIR, load_reference
from .schema import SCHEMA_VERSION, apply_schema


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="banking-data", description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)

    validate = subcommands.add_parser(
        "validate-reference",
        help="Apply the P0 schema to an in-memory DuckDB and validate reference extracts.",
    )
    validate.add_argument("--reference-dir", type=Path, default=REFERENCE_DIR)
    validate.add_argument("--calibration-dir", type=Path, default=CALIBRATION_DIR)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "validate-reference":
        connection = duckdb.connect()
        apply_schema(connection)
        summary = load_reference(connection, args.reference_dir)
        calibration = load_calibration(args.calibration_dir)
        print(
            json.dumps(
                {
                    "schema_version": SCHEMA_VERSION,
                    "reference": asdict(summary),
                    "calibration_targets": len(calibration.targets),
                    "calibration_sources": len(calibration.sources),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    raise AssertionError(f"unknown command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
