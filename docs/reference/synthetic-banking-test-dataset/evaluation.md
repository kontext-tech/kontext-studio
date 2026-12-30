# Evaluating data agents

The evaluation bundle lives under `tools/banking-test-data/eval/` and is separate from
the agent-visible dataset. The [evaluation pack README](../../../tools/banking-test-data/eval/README.md)
documents its layout and publishing rules; this page describes the tracks and
metric scope.

## Tracks

- **Track A — SQL and semantic correctness:** `eval/questions.jsonl` contains 119
  deterministic SQL questions across customer, account, transaction, payment,
  application, hardship, insurance, geography, consent, complaint, and reconciliation
  domains.
- **Track B — Python deterministic analytics:** `eval/python/tasks.jsonl` contains 30
  descriptive tasks with reference SQL, expected scalar kinds, and tolerances.
- **Track C — Predictive modeling:** `eval/modeling/tasks.jsonl` defines hardship
  onset, 90+ days-past-due risk, and card-spend forecast tasks; `splits/` records
  feature cutoffs and label horizons, and `baselines/` records baseline/threshold
  policy. Snapshots are built with `build-modeling-snapshot`; every date-bearing
  table is filtered by the feature cutoff and post-cutoff outcome fields are masked.
  Testing snapshots exclude hardship labels, while training snapshots include labels
  only through the train horizon. Classification and regression metrics are
  implemented in `banking_test_data.modeling_eval`.

## Running the SQL baseline

```bash
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data run-sql-eval \
  --database /tmp/banking-smoke.duckdb \
  --questions tools/banking-test-data/eval/questions.jsonl \
  --expected tools/banking-test-data/eval/expected/smoke-20261130.json
```

The runner executes each reference query read-only and compares canonical result
hashes. Expected smoke results are committed under `eval/expected/`.

## Metrics

The focused ADK-inspired metric set prioritizes deterministic correctness, numeric
grounding, definition/method adherence, safety/privacy, and reproducibility. Efficiency
is informational only. The evaluation pack ships single-turn SQL/Python task packs;
scripted multi-turn scenarios and LLM user simulation are later extensions. Held-out
test labels and expected answers must never be published in the reference docs.

For the modeling protocol and leakage rules, see the
[predictive modeling README](../../../tools/banking-test-data/eval/modeling/README.md).
For dataset construction and the sample project, see
[generation and publishing](generation.md) and the [overview](overview.md).
