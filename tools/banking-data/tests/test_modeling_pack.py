from __future__ import annotations

import duckdb
import pytest
from banking_data.generator import generate_dataset
from banking_data.modeling_eval import (
    build_snapshot,
    evaluate_predictions,
    load_modeling_pack,
    regression_metrics,
)
from banking_data.profiles import SMOKE
from banking_data.schema import apply_schema


def test_modeling_pack_and_snapshots(tmp_path) -> None:
    pack = load_modeling_pack()
    assert len(pack["tasks"]) == 3
    assert set(pack["splits"]) == {"hardship_onset", "arrears_90dpd", "card_spend_forecast"}
    assert all("baselines" in task for task in pack["tasks"])

    source = tmp_path / "source.duckdb"
    connection = duckdb.connect(str(source))
    try:
        apply_schema(connection)
        generate_dataset(connection, SMOKE, 20261130)
    finally:
        connection.close()

    test_db = tmp_path / "test.duckdb"
    build_snapshot(source, test_db, "2026-06-30")
    connection = duckdb.connect(str(test_db), read_only=True)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
            ).fetchall()
        }
        assert "hardship_case" not in tables
        assert (
            connection.execute("SELECT MAX(posting_date) FROM transaction")
            .fetchone()[0]
            .isoformat()
            <= "2026-06-30"
        )
        assert (
            connection.execute("SELECT MAX(balance_date) FROM account_balance_daily")
            .fetchone()[0]
            .isoformat()
            <= "2026-06-30"
        )
    finally:
        connection.close()

    train_db = tmp_path / "train.duckdb"
    build_snapshot(source, train_db, "2026-05-31", include_labels=True, label_end="2026-08-31")
    connection = duckdb.connect(str(train_db), read_only=True)
    try:
        assert connection.execute("SELECT COUNT(*) FROM hardship_case").fetchone()[0] > 0
        assert (
            connection.execute("SELECT MAX(CAST(opened_at AS DATE)) FROM hardship_case")
            .fetchone()[0]
            .isoformat()
            <= "2026-08-31"
        )
    finally:
        connection.close()


def test_modeling_metrics() -> None:
    classification = evaluate_predictions(
        {"metrics": ["auroc", "pr_auc", "brier"]},
        [0, 1, 0, 1],
        [0.1, 0.9, 0.2, 0.8],
    )
    assert classification["auroc"] == 1.0
    assert classification["pr_auc"] == 1.0
    assert classification["brier"] == pytest.approx(0.025)
    regression = regression_metrics([10.0, 20.0], [12.0, 18.0])
    assert regression["mae"] == 2.0
    assert regression["mape"] == pytest.approx(0.15)
