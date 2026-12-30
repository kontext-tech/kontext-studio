from __future__ import annotations

import duckdb
import pytest
from banking_test_data.generator import generate_dataset
from banking_test_data.modeling_eval import (
    LABEL_TABLES,
    SNAPSHOT_FILTERS,
    STATIC_TABLES,
    average_precision,
    build_snapshot,
    evaluate_predictions,
    load_modeling_pack,
    regression_metrics,
)
from banking_test_data.profiles import SMOKE
from banking_test_data.schema import apply_schema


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
        cutoff_day_applications = connection.execute(
            """
            SELECT COUNT(*) FROM application
            WHERE CAST(submitted_at AS DATE) <= DATE '2026-06-30'
            """
        ).fetchone()[0]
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
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM account WHERE open_date > DATE '2026-06-30'"
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM customer WHERE customer_since > DATE '2026-06-30'"
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM account_limit_history "
                "WHERE effective_from > DATE '2026-06-30'"
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM account WHERE close_date > DATE '2026-06-30'"
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM card WHERE cancelled_at > DATE '2026-06-30'"
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM application WHERE decision_at > DATE '2026-06-30'"
            ).fetchone()[0]
            == 0
        )
        assert (
            connection.execute("SELECT COUNT(*) FROM application").fetchone()[0]
            == cutoff_day_applications
        )
        assert all(
            connection.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema = 'main' AND table_name = ?",
                [table],
            ).fetchone()[0]
            == 0
            for table in LABEL_TABLES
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
        assert (
            connection.execute("SELECT MAX(CAST(event_at AS DATE)) FROM hardship_event")
            .fetchone()[0]
            .isoformat()
            <= "2026-08-31"
        )
        snapshot_tables = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
            ).fetchall()
        }
        assert snapshot_tables == set(STATIC_TABLES) | set(SNAPSHOT_FILTERS) | set(LABEL_TABLES)
    finally:
        connection.close()


def test_snapshot_filters_cover_every_schema_table() -> None:
    connection = duckdb.connect()
    try:
        apply_schema(connection)
        schema_tables = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
            ).fetchall()
        }
    finally:
        connection.close()
    covered = set(STATIC_TABLES) | set(SNAPSHOT_FILTERS) | set(LABEL_TABLES)
    assert covered == schema_tables
    assert not (set(STATIC_TABLES) & set(SNAPSHOT_FILTERS))
    assert not (set(SNAPSHOT_FILTERS) & set(LABEL_TABLES))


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
    assert regression["rmse"] == pytest.approx(2.0)
    tied = average_precision([1, 0], [0.5, 0.5])
    reversed_tied = average_precision([0, 1], [0.5, 0.5])
    assert tied == reversed_tied == pytest.approx(0.5)
    assert set(evaluate_predictions({"metrics": ["auroc"]}, [0, 1], [0.1, 0.9])) == {"auroc"}
    assert evaluate_predictions({"metrics": ["mae"]}, [1.0], [2.0]) == {"mae": 1.0}
    with pytest.raises(ValueError):
        evaluate_predictions({"metrics": []}, [1], [1.0])
