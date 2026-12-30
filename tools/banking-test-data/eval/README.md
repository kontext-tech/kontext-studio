# Synthetic Banking Test Dataset evaluation pack

This directory holds the agent evaluation assets for the Synthetic Banking Test
Dataset. It is separate from the agent-visible database and must not contain
held-out answers or labels in published reference docs. See the
[developer evaluation guide](../../../docs/reference/synthetic-banking-test-dataset/evaluation.md)
for the metric scope and runner contract.

## Layout

| Path | Track | Contents |
| --- | --- | --- |
| `questions.jsonl` | A — SQL | 119 deterministic questions with reference SQL, category, difficulty, split, and tags |
| `expected/smoke-20261130.json` | A — SQL | Canonical result hashes for the committed smoke profile under seed `20261130` |
| `python/tasks.jsonl` | B — Python analytics | 30 descriptive tasks with reference SQL, expected scalar kind, tolerance, and split |
| `modeling/tasks.jsonl` | C — predictive modeling | Hardship onset, 90+ days-past-due, and card-spend forecast contracts |
| `modeling/splits/` | C — predictive modeling | Per-task feature cutoffs, label horizons, group keys, and leakage policy |
| `modeling/baselines/` | C — predictive modeling | Baseline models and threshold policy |
| `modeling/README.md` | C — predictive modeling | Snapshot and label-handling rules |

## Running

Generate a smoke database from the repository root, then run the SQL baseline:

```bash
PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data generate \
  --profile smoke --seed 20261130 --out /tmp/banking-smoke.duckdb

PYTHONPATH=tools/banking-test-data uv run python -m banking_test_data run-sql-eval \
  --database /tmp/banking-smoke.duckdb \
  --questions tools/banking-test-data/eval/questions.jsonl \
  --expected tools/banking-test-data/eval/expected/smoke-20261130.json
```

`run-sql-eval` executes each reference query read-only, canonicalizes columns and
sorted rows, and compares result hashes. Use `--write-expected` only when
intentionally refreshing the committed baseline.

Track B tasks are task contracts with reference SQL and expected scalar kinds;
automated Python scoring and scripted multi-turn scenarios remain extensions.
Track C snapshots are built with `build-modeling-snapshot` and scored with
`banking_test_data.modeling_eval.evaluate_predictions`.

## Publishing rules

- Keep smoke expected results committed only when they contain no held-out data.
- Never publish test labels, test snapshots, evaluator-only future rows, or
  held-out task answers in the docs site.
- Test snapshots exclude hardship labels; training snapshots include labels only
  through the train label horizon.
