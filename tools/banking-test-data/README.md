# Synthetic Banking Test Dataset tooling

Deterministic generator and validation utilities for the Synthetic Banking Test
Dataset described in
[`docs/development/synthetic-banking-test-dataset-plan.md`](../../docs/development/synthetic-banking-test-dataset-plan.md).

## Quick check

```bash
uv run pytest tools/banking-test-data/tests
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data validate-reference
```

Generate the smoke dataset (DuckDB + manifest + optional CSV exports):

```bash
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data generate \
  --profile smoke --seed 20261130 \
  --out /tmp/banking-smoke.duckdb \
  --export-dir /tmp/banking-smoke-export
```

Generate the 25,000-customer standard dataset:

```bash
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data generate \
  --profile standard --seed 20261130 \
  --out /tmp/banking-standard.duckdb
```

Run the CLI from `tools/banking-test-data` (where `PYTHONPATH` is not needed) or from
the repository root with `PYTHONPATH=tools/banking-test-data`. Both profiles validate end
to end; see
[`docs/reference/synthetic-banking-test-dataset/generation.md`](../../docs/reference/synthetic-banking-test-dataset/generation.md)
for the measured standard build size and runtime.

Package a generated database for release (gzip chunks plus a verification manifest
that records the dataset, schema, generator, and geography versions):

```bash
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data package-artifact \
  --database /tmp/banking-standard.duckdb \
  --manifest /tmp/banking-standard.manifest.json \
  --out-dir /tmp/banking-release
```

## Layout

- `schema.sql` — canonical core-banking DuckDB schema.
- `banking_test_data/` — schema loader, deterministic RNG/ID helpers, reference and
  calibration loaders, generators, validation, evaluation, CLI.
- `reference/` — committed ASGS Edition 4 reference extracts, synthetic product/
  merchant/branch seeds, and provenance notes.
- `calibration/` — frozen calibration targets and source register.
- `eval/` — SQL, Python, and predictive-modeling evaluation packs.
- `tests/` — generator, schema, reference, calibration, artifact, and eval-pack tests.
