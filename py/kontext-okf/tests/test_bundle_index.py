"""Tests for OKF bundle index generation (§8) and tolerant loading."""

from __future__ import annotations

from kontext.okf import (
    OkfBundle,
    OkfConcept,
    load_bundle,
    write_bundle,
)


def _bundle() -> OkfBundle:
    return OkfBundle(
        name="demo",
        concepts=[
            OkfConcept(
                id="tables/orders",
                type="BigQuery Table",
                title="Orders",
                description="One row per order.",
            ),
            OkfConcept(id="tables/customers", type="BigQuery Table", title="Customers"),
            OkfConcept(
                id="metrics/revenue",
                type="Metric",
                title="Revenue",
                description="Recognized revenue.",
            ),
            OkfConcept(id="notes", type="Reference", title="Notes"),
        ],
    )


class TestIndexGeneration:
    def test_root_index_declares_okf_version(self, tmp_path) -> None:
        root = tmp_path / "bundle"
        write_bundle(_bundle(), root)
        index = (root / "index.md").read_text(encoding="utf-8")
        assert 'okf_version: "0.3"' in index
        assert "# Subdirectories" in index
        assert "(tables/index.md)" in index
        assert "# Concepts" in index
        assert "(notes.md)" in index

    def test_subdirectory_index_lists_concepts(self, tmp_path) -> None:
        root = tmp_path / "bundle"
        write_bundle(_bundle(), root)
        index = (root / "tables" / "index.md").read_text(encoding="utf-8")
        assert "[Orders](orders.md)" in index
        assert "One row per order." in index
        # Non-root index carries no frontmatter (§8).
        assert not index.startswith("---")

    def test_index_files_are_not_loaded_as_concepts(self, tmp_path) -> None:
        root = tmp_path / "bundle"
        write_bundle(_bundle(), root)
        reloaded = load_bundle(root)
        assert sorted(c.id or "" for c in reloaded) == [
            "metrics/revenue",
            "notes",
            "tables/customers",
            "tables/orders",
        ]

    def test_write_index_can_be_disabled(self, tmp_path) -> None:
        root = tmp_path / "bundle"
        write_bundle(_bundle(), root, write_index=False)
        assert not (root / "index.md").exists()


class TestLoadWarnings:
    def test_unparseable_concept_frontmatter_becomes_a_warning(self, tmp_path) -> None:
        root = tmp_path / "bundle"
        root.mkdir()
        (root / "broken.md").write_text("---\ntype: [unclosed\n---\n", encoding="utf-8")
        loaded = load_bundle(root)
        assert list(loaded) == []
        assert any("broken.md" in warning for warning in loaded.warnings)
