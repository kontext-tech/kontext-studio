# Banking reference dataset tooling

Deterministic generator and validation utilities for the synthetic Australian
banking reference dataset described in
[`docs/development/banking-reference-dataset-plan.md`](../../docs/development/banking-reference-dataset-plan.md).

## Quick check

```bash
uv run pytest tools/banking-data/tests
uv run python -m banking_data validate-reference
```

Generate the smoke dataset (DuckDB + manifest + optional CSV exports):

```bash
uv run python -m banking_data generate \
  --profile smoke --seed 20261130 \
  --out /tmp/banking-smoke.duckdb \
  --export-dir /tmp/banking-smoke-export
```

Generate the 25,000-customer standard dataset:

```bash
uv run python -m banking_data generate \
  --profile standard --seed 20261130 \
  --out /tmp/banking-standard.duckdb
```

Run the CLI from `tools/banking-data` (or set `PYTHONPATH=tools/banking-data`) so the
`banking_data` package is importable. Both profiles validate end to end; see
[`docs/reference/banking-dataset/generation.md`](../../docs/reference/banking-dataset/generation.md)
for the measured standard build size and runtime.

## Layout

- `schema.sql` — canonical core-banking DuckDB schema.
- `banking_data/` — schema loader, deterministic RNG/ID helpers, reference and
  calibration loaders, generators, validation, evaluation, CLI.
- `reference/` — committed ASGS Edition 4 reference extracts, synthetic product/
  merchant/branch seeds, and provenance notes.
- `calibration/` — frozen calibration targets and source register.
- `eval/` — SQL, Python, and predictive-modeling evaluation packs.
- `tests/` — generator, schema, reference, calibration, and eval-pack tests.
