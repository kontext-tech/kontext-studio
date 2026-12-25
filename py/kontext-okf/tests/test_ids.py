"""Tests for concept id validation (bundle path safety)."""

from __future__ import annotations

import pytest

from kontext.okf import concept_file_path, validate_concept_id


class TestConceptIds:
    @pytest.mark.parametrize(
        "concept_id",
        ["notes", "metrics/revenue", "tables/bronze.orders", "team/Finance/ARR"],
    )
    def test_valid_ids_pass(self, concept_id: str) -> None:
        assert validate_concept_id(concept_id) == concept_id

    @pytest.mark.parametrize(
        "concept_id",
        [
            "",
            "/metrics/revenue",
            "metrics/revenue/",
            "metrics//revenue",
            "metrics/../secret",
            "../etc/passwd",
            "./metrics",
            "metrics/revenue.md",
            "metrics/log",
            "metrics/INDEX",
            "has space/x",
            "bad\\path",
            "a:b",
        ],
    )
    def test_unsafe_ids_are_rejected(self, concept_id: str) -> None:
        with pytest.raises(ValueError):
            validate_concept_id(concept_id)

    def test_concept_file_path_stays_inside_root(self, tmp_path) -> None:
        path = concept_file_path(tmp_path, "metrics/revenue")
        assert path == tmp_path / "metrics" / "revenue.md"
        with pytest.raises(ValueError):
            concept_file_path(tmp_path, "../../evil")
