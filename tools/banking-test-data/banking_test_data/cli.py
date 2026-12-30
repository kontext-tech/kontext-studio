"""Command-line entry points for the synthetic banking test dataset tooling."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

import duckdb

from .artifact import package_artifact
from .calibration import CALIBRATION_DIR, load_calibration
from .db import fetch_scalar
from .eval_runner import run_sql_pack
from .exports import export_csv
from .generator import generate_dataset
from .manifest import build_manifest, write_manifest
from .modeling_eval import build_snapshot
from .profiles import DEFAULT_AS_OF, DEFAULT_SEED, get_profile
from .python_eval_pack import build_python_tasks, write_python_pack
from .reference import REFERENCE_DIR, load_reference
from .schema import SCHEMA_VERSION, apply_schema
from .sql_eval_pack import DEFAULT_SQL_EVAL_DIR, build_sql_questions, write_sql_pack
from .validation import validate_dataset


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="banking-test-data", description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)

    validate = subcommands.add_parser(
        "validate-reference",
        help="Apply the P0 schema to an in-memory DuckDB and validate reference extracts.",
    )
    validate.add_argument("--reference-dir", type=Path, default=REFERENCE_DIR)
    validate.add_argument("--calibration-dir", type=Path, default=CALIBRATION_DIR)

    generate = subcommands.add_parser(
        "generate",
        help="Generate a deterministic banking DuckDB dataset.",
    )
    generate.add_argument("--profile", default="smoke", choices=("smoke", "standard"))
    generate.add_argument("--seed", type=int, default=DEFAULT_SEED)
    generate.add_argument("--as-of-date", default=DEFAULT_AS_OF.isoformat())
    generate.add_argument("--out", type=Path, required=True)
    generate.add_argument("--manifest", type=Path, default=None)
    generate.add_argument("--export-dir", type=Path, default=None)
    generate.add_argument("--reference-dir", type=Path, default=REFERENCE_DIR)
    generate.add_argument("--calibration-dir", type=Path, default=CALIBRATION_DIR)

    build_eval = subcommands.add_parser(
        "build-eval",
        help="Write the deterministic SQL evaluation question pack.",
    )
    build_eval.add_argument("--out-dir", type=Path, default=DEFAULT_SQL_EVAL_DIR)

    run_eval = subcommands.add_parser(
        "run-sql-eval",
        help="Execute the SQL evaluation pack against a DuckDB dataset.",
    )
    run_eval.add_argument("--database", type=Path, required=True)
    run_eval.add_argument(
        "--questions", type=Path, default=DEFAULT_SQL_EVAL_DIR / "questions.jsonl"
    )
    run_eval.add_argument("--expected", type=Path, default=None)
    run_eval.add_argument("--write-expected", type=Path, default=None)

    package = subcommands.add_parser(
        "package-artifact",
        help="Compress, chunk, and manifest a generated dataset for publishing.",
    )
    package.add_argument("--database", type=Path, required=True)
    package.add_argument("--manifest", type=Path, required=True)
    package.add_argument("--out-dir", type=Path, required=True)
    package.add_argument("--chunk-bytes", type=int, default=1_500_000_000)

    snapshot = subcommands.add_parser(
        "build-modeling-snapshot",
        help="Build a cutoff-truncated DuckDB snapshot for Track C modeling.",
    )
    snapshot.add_argument("--source", type=Path, required=True)
    snapshot.add_argument("--out", type=Path, required=True)
    snapshot.add_argument("--cutoff-date", required=True)
    snapshot.add_argument("--include-labels", action="store_true")
    snapshot.add_argument("--label-end", default=None)
    return parser


def _row_counts(connection: duckdb.DuckDBPyConnection) -> dict[str, int]:
    tables = [
        str(row[0])
        for row in connection.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_type = 'BASE TABLE' ORDER BY table_name"
        ).fetchall()
    ]
    return {
        table: int(fetch_scalar(connection, f'SELECT COUNT(*) FROM "{table}"')) for table in tables
    }


def _run_generate(args: argparse.Namespace) -> int:
    profile = get_profile(args.profile)
    if args.as_of_date != DEFAULT_AS_OF.isoformat():
        profile = replace(profile, as_of_date=date.fromisoformat(args.as_of_date))
    calibration = load_calibration(args.calibration_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.unlink(missing_ok=True)
    manifest_path = args.manifest or args.out.with_suffix(".manifest.json")
    manifest_path.unlink(missing_ok=True)

    connection = duckdb.connect(str(args.out))
    try:
        apply_schema(connection)
        summary = generate_dataset(connection, profile, args.seed, args.reference_dir)
        invariants = validate_dataset(connection)
        exported: list[str] = []
        if args.export_dir is not None:
            exported = [str(path) for path in export_csv(connection, args.export_dir)]
        connection.execute("CHECKPOINT")
        row_counts = _row_counts(connection)
        manifest = build_manifest(
            connection,
            profile=profile.name,
            seed=args.seed,
            as_of_date=profile.as_of_date.isoformat(),
            history_start=profile.history_start.isoformat(),
            duckdb_version=duckdb.__version__,
            reference_counts=row_counts,
            invariant_results=invariants,
            calibration_targets_sha256=hashlib.sha256(
                (args.calibration_dir / "targets.json").read_bytes()
            ).hexdigest(),
        )
        manifest["calibration_targets"] = len(calibration.targets)
        write_manifest(manifest_path, manifest)
    finally:
        connection.close()
    print(
        json.dumps(
            {
                "database": str(args.out),
                "manifest": str(manifest_path),
                "summary": summary,
                "invariants": invariants,
                "exported_files": exported,
                "logical_hash": manifest["logical_hash"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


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
    if args.command == "generate":
        return _run_generate(args)
    if args.command == "build-eval":
        path = write_sql_pack(args.out_dir)
        python_path = write_python_pack(args.out_dir / "python")
        print(
            json.dumps(
                {
                    "questions": str(path),
                    "count": len(build_sql_questions()),
                    "python_tasks": str(python_path),
                    "python_count": len(build_python_tasks()),
                },
                indent=2,
            )
        )
        return 0
    if args.command == "run-sql-eval":
        outcome = run_sql_pack(
            args.database,
            args.questions,
            expected_path=args.expected,
            write_expected=args.write_expected,
        )
        print(
            json.dumps(
                {
                    "questions": outcome["questions"],
                    "passed": outcome["passed"],
                    "failures": outcome["failures"],
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if not outcome["failures"] else 1
    if args.command == "package-artifact":
        result = package_artifact(
            args.database,
            args.manifest,
            args.out_dir,
            chunk_bytes=args.chunk_bytes,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.command == "build-modeling-snapshot":
        counts = build_snapshot(
            args.source,
            args.out,
            args.cutoff_date,
            include_labels=args.include_labels,
            label_end=args.label_end,
        )
        print(
            json.dumps({"snapshot": str(args.out), "row_counts": counts}, indent=2, sort_keys=True)
        )
        return 0
    raise AssertionError(f"unknown command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
