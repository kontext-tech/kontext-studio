"""Durable, lake-native store for OKF concepts.

Concepts are persisted as **real OKF bundle markdown files** under the project's
``.okf`` system folder (e.g. ``.okf/tables/bronze.orders.md``). This means the
on-disk storage format *is* the OKF exchange format: what you store is what you
export/import, with zero translation. Files are human-readable and editable in
any text editor, and the folder is hidden from the file browser UI via the
``SYSTEM_MANAGED_PROJECT_FILE_PREFIXES`` convention (alongside ``.lakehouse``
and ``.knowledge``).

This is the single durable home for all OKF concepts — both machine-generated
(from the enrichment job) and human-authored (from the knowledge editor UI).
Both paths write here and both are projected into the unified knowledge index
via :meth:`CatalogIndexService.index_okf_concepts`.

Loading is tolerant (OKF v0.3): a broken or non-concept file is reported as a
warning and skipped, never treated as an empty store, and never deleted by a
subsequent write of its siblings.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from .bundle import OkfBundle, load_bundle, write_bundle
from .concept import OkfConcept
from .frontmatter import concept_from_frontmatter
from .ids import concept_file_path, validate_concept_id

logger = logging.getLogger(__name__)


class OkfConceptStore:
    """A durable, OKF-bundle-backed store of concepts for one project.

    Each concept is stored as a ``*.md`` file inside the bundle directory, keyed
    by its OKF concept id (the file path within the bundle, sans ``.md``).
    Upserts write only the changed concept files and then regenerate the index
    files, so unrelated files (including ones that failed to parse) survive.
    The store is safe for single-writer access (the enrichment job and the API);
    concurrent writers are not synchronized by design.
    """

    def __init__(self, bundle_dir: str | os.PathLike[str]) -> None:
        self._dir = Path(bundle_dir)

    @classmethod
    def for_project(cls, project_id: str) -> OkfConceptStore:
        """Build a store at the conventional project ``.okf`` storage location."""
        # Late import to avoid a hard dependency on kontext-common at module
        # load time; this keeps the okf package importable in isolation for
        # unit tests that construct the store from an explicit path.
        from kontext.common.utils.file_storage import (
            OKF_PROJECT_FILE_PREFIX,
            get_project_storage_path,
        )

        return cls(get_project_storage_path(project_id, OKF_PROJECT_FILE_PREFIX))

    @property
    def path(self) -> Path:
        """The absolute path of the backing bundle directory."""
        return self._dir

    def load(self) -> OkfBundle:
        """Load the backing bundle tolerantly.

        Returns an empty bundle when nothing is stored yet. Per-file problems
        are collected in :attr:`OkfBundle.warnings` instead of raising.
        """
        if not self._dir.is_dir():
            return OkfBundle(name=self._dir.name)
        try:
            return load_bundle(self._dir)
        except Exception as exc:  # pragma: no cover - defensive: dir vanished/unreadable
            logger.warning("Failed to read OKF concept store %s: %s", self._dir, exc)
            return OkfBundle(name=self._dir.name, warnings=[str(exc)])

    def list_concepts_with_warnings(self) -> tuple[list[OkfConcept], list[str]]:
        """Return all stored concepts plus any per-file load warnings."""
        bundle = self.load()
        for warning in bundle.warnings:
            logger.warning("OKF concept store %s: %s", self._dir, warning)
        return bundle.to_list(), list(bundle.warnings)

    def list_concepts(self) -> list[OkfConcept]:
        """Return all stored concepts. Returns ``[]`` if none exist yet."""
        concepts, _warnings = self.list_concepts_with_warnings()
        return concepts

    def get_concept(self, concept_id: str) -> OkfConcept | None:
        """Return a single concept by id, or ``None`` if not present."""
        try:
            target = concept_file_path(self._dir, concept_id)
        except ValueError:
            return None
        if not target.is_file():
            return None
        try:
            text = target.read_text(encoding="utf-8")
            concept = concept_from_frontmatter(text)
        except (OSError, ValueError) as exc:
            logger.warning("Failed to read OKF concept %s: %s", target, exc)
            return None
        return concept.model_copy(update={"id": concept_id})

    def upsert_concepts(self, concepts: list[OkfConcept]) -> int:
        """Insert or replace concepts, keyed by id. Returns the count stored.

        Validates every id first so an unsafe path is rejected before any write.
        Reads the existing loadable bundle, merges the new concepts by id, and
        writes the bundle; unlisted or unreadable files on disk are left alone.
        """
        if not concepts:
            return 0
        for concept in concepts:
            validate_concept_id(concept.id or "concepts/untitled")

        bundle = self.load()
        for concept in concepts:
            bundle.add(concept)
        write_bundle(bundle, self._dir)
        return len(concepts)

    def delete_concept(self, concept_id: str) -> bool:
        """Delete one concept file and refresh the index files.

        Returns whether the concept existed. Never deletes other files, so a
        concept that failed to parse cannot be wiped by deleting a sibling.
        """
        target = concept_file_path(self._dir, concept_id)
        if not target.is_file():
            return False
        target.unlink()
        if self._dir.is_dir():
            bundle = self.load()
            write_bundle(bundle, self._dir)
        return True

    def clear(self) -> int:
        """Delete all stored concepts. Returns the count removed."""
        count = len(self.list_concepts())
        if count and self._dir.exists():
            import shutil

            shutil.rmtree(self._dir, ignore_errors=True)
        return count
