# Banking reference dataset tooling

Deterministic generator and validation utilities for the synthetic Australian
banking reference dataset described in
[`docs/development/banking-reference-dataset-plan.md`](../../docs/development/banking-reference-dataset-plan.md).

## Phase 0 quick check

```bash
uv run pytest tools/banking-data/tests
uv run python -m banking_data validate-reference
```

Run the CLI from `tools/banking-data` (or set `PYTHONPATH=tools/banking-data`) so the
`banking_data` package is importable.

## Layout

- `schema.sql` — canonical P0 DuckDB schema.
- `banking_data/` — schema loader, deterministic RNG/ID helpers, reference and
  calibration loaders, CLI.
- `reference/` — committed ASGS Edition 4 reference extracts, synthetic product/
  merchant/branch seeds, and provenance notes.
- `calibration/` — frozen calibration targets and source register.
- `tests/` — Phase 0 tests.
