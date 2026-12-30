# Predictive modeling evaluation (Track C)

This directory defines the Phase 5 predictive-modeling tasks and split contracts.
Tasks use the `standard` profile, temporal feature cutoffs and label horizons, and
withheld test labels. The training snapshot may include labels through the train
label horizon; the test snapshot contains features only.

- `tasks.jsonl` — task catalog, label source, metrics, baselines, and minimum events.
- `splits/*.json` — per-task temporal cutoffs, group key, and leakage policy.
- `baselines/baselines.json` — baseline lists and initial threshold policy.

Build a snapshot with the generator CLI (`build-modeling-snapshot`) and evaluate
predictions with `banking_test_data.modeling_eval.evaluate_predictions`. Test labels and
evaluator-only future rows must never enter the agent-visible snapshot.
