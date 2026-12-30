# Banking reference dataset tooling

Deterministic generator and validation utilities for the synthetic Australian
banking reference dataset described in
[`docs/development/banking-reference-dataset-plan.md`](../../docs/development/banking-reference-dataset-plan.md).

## Quick check

```bash
uv run pytest tools/banking-data/tests
uv run python -m banking_data validate-reference
```

Generate the Phase 1 smoke dataset (DuckDB + manifest + optional CSV exports):

```bash
uv run python -m banking_data generate \
  --profile smoke --seed 20261130 \
  --out /tmp/banking-smoke.duckdb \
  --export-dir /tmp/banking-smoke-export
```

Run the CLI from `tools/banking-data` (or set `PYTHONPATH=tools/banking-data`) so the
`banking_data` package is importable. Phase 1 currently validates the `smoke`
profile end to end; the `standard` scale path is present but not yet benchmarked
for large-profile generation.

## Layout

- `schema.sql` — canonical P0 DuckDB schema.
- `banking_data/` — schema loader, deterministic RNG/ID helpers, reference and
  calibration loaders, CLI.
- `reference/` — committed ASGS Edition 4 reference extracts, synthetic product/
  merchant/branch seeds, and provenance notes.
- `calibration/` — frozen calibration targets and source register.
- `tests/` — Phase 0 tests.
