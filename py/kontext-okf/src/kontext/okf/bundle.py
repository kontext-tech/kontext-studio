"""OKF bundle directory I/O.

An OKF *bundle* is a self-contained directory of concept markdown files. The
concept id is the file's path within the bundle (with the ``.md`` suffix
removed), per the OKF spec. This module reads/writes a bundle directory and is
the unit of distribution for portable knowledge exchange.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from .concept import OkfConcept
from .frontmatter import concept_from_frontmatter, concept_to_frontmatter
from .ids import CONCEPT_SUFFIX, concept_file_path, is_valid_concept_id

logger = logging.getLogger(__name__)

#: Reserved filenames that carry directory structure/history, not concepts
#: (OKF §3.1). They are never parsed as concept documents.
_RESERVED_FILENAMES = frozenset({"index.md", "log.md"})

#: Root ``index.md`` filename.
_INDEX_FILENAME = "index.md"

#: History file that carries dated change entries (OKF §9).
_LOG_FILENAME = "log.md"

#: OKF version declared in the root ``index.md`` frontmatter (OKF §12).
_OKF_VERSION = "0.3"

#: Bundle-root ``index.md`` frontmatter keys defined by OKF v0.3 §8.1.
_BUNDLE_METADATA_KEYS = ("title", "description", "license")


class OkfBundleReadError(RuntimeError):
    """Raised when a bundle directory itself cannot be read (e.g. missing)."""


class OkfBundle:
    """An in-memory OKF bundle: a named collection of concepts.

    Lightweight value object. Use :func:`load_bundle` to read a directory and
    :func:`write_bundle` to materialize one. Concepts are keyed by their OKF
    concept id (the file path within the bundle, sans ``.md``).

    ``metadata`` carries the bundle-root ``index.md`` frontmatter (OKF v0.3
    §8.1: ``title``, ``description``, ``license``) so it survives a
    load/write round trip. ``warnings`` collects per-file problems found while
    loading (skipped non-concept files, unparseable concepts) instead of
    failing the whole bundle.
    """

    def __init__(
        self,
        name: str,
        concepts: list[OkfConcept] | None = None,
        *,
        metadata: dict[str, Any] | None = None,
        warnings: list[str] | None = None,
    ) -> None:
        self.name = name
        self.metadata: dict[str, Any] = dict(metadata or {})
        self.warnings: list[str] = list(warnings or [])
        self.concepts: dict[str, OkfConcept] = {}
        for concept in concepts or []:
            self.concepts[concept.id or "concepts/untitled"] = concept

    def __len__(self) -> int:
        return len(self.concepts)

    def __iter__(self) -> Iterator[OkfConcept]:
        return iter(self.concepts.values())

    def add(self, concept: OkfConcept) -> None:
        self.concepts[concept.id or "concepts/untitled"] = concept

    def get(self, concept_id: str) -> OkfConcept | None:
        return self.concepts.get(concept_id)

    def to_list(self) -> list[OkfConcept]:
        return list(self.concepts.values())


def _read_root_index_metadata(root: Path) -> dict[str, Any]:
    """Read bundle metadata from the root ``index.md`` frontmatter (§8.1)."""
    index_path = root / _INDEX_FILENAME
    if not index_path.is_file():
        return {}
    try:
        text = index_path.read_text(encoding="utf-8")
    except OSError:
        return {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end_index = next(
        (i for i in range(1, len(lines)) if lines[i].strip() == "---"),
        None,
    )
    if end_index is None:
        return {}
    try:
        data = yaml.safe_load("\n".join(lines[1:end_index]))
    except yaml.YAMLError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        str(key): value
        for key, value in data.items()
        if key in {"okf_version", *_BUNDLE_METADATA_KEYS}
    }


def load_bundle(bundle_dir: str | Path) -> OkfBundle:
    """Read an OKF bundle directory into an :class:`OkfBundle`.

    Every ``*.md`` file under the directory (recursively) that has frontmatter
    with a non-empty ``type`` is parsed as a concept. The concept id is the
    file's path relative to ``bundle_dir`` with the ``.md`` suffix removed
    (POSIX-separated), matching OKF §2 — a declared frontmatter ``id`` never
    overrides the path.

    Loading is tolerant, per OKF v0.3: a ``.md`` file without frontmatter or
    ``type`` is not a concept (§3.2), and an unparseable concept is skipped
    rather than failing the whole bundle. Both are collected in
    :attr:`OkfBundle.warnings`. Raises :class:`OkfBundleReadError` only when
    the directory itself is missing.
    """
    root = Path(bundle_dir)
    if not root.is_dir():
        raise OkfBundleReadError(f"Bundle directory not found: {root}")

    bundle = OkfBundle(name=root.name, metadata=_read_root_index_metadata(root))
    for path in sorted(root.rglob(f"*{CONCEPT_SUFFIX}")):
        if path.name in _RESERVED_FILENAMES:
            # ``index.md`` / ``log.md`` are reserved structural files, not
            # concepts (OKF §3.1); skip them entirely.
            continue
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            # Dot-paths are not part of the bundle (§3.2).
            continue
        relative = path.relative_to(root).with_suffix("")
        concept_id = relative.as_posix()
        try:
            concept = concept_from_frontmatter(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            bundle.warnings.append(f"{relative.as_posix()}.md: skipped ({exc})")
            continue
        # The file path is the concept's identity (OKF §2).
        concept = concept.model_copy(update={"id": concept_id})
        bundle.add(concept)
    logger.debug("Loaded OKF bundle %s with %d concepts", root, len(bundle))
    return bundle


def write_bundle(
    bundle: OkfBundle,
    bundle_dir: str | Path,
    *,
    write_index: bool = True,
    prune_unlisted: bool = False,
) -> Path:
    """Materialize an :class:`OkfBundle` to a directory of markdown files.

    Returns the written directory path. Parent directories are created. Each
    concept becomes ``<bundle_dir>/<concept_id>.md``; the concept id is
    validated first so a bad id cannot write outside the bundle directory.

    When ``write_index`` is true (the default) a progressive-disclosure
    ``index.md`` is generated for the bundle root and every subdirectory, per
    OKF §8. The root ``index.md`` preserves bundle metadata (``title``,
    ``description``, ``license``) and declares the current ``okf_version``
    (§8.1, §12).

    Files already on disk that are not part of ``bundle`` are left untouched
    (unless ``prune_unlisted``), so a concept that failed to parse during a
    tolerant load is never deleted by a rewrite of its siblings.
    """
    root = Path(bundle_dir)
    root.mkdir(parents=True, exist_ok=True)

    for concept in bundle:
        concept_id = concept.id or "concepts/untitled"
        if not is_valid_concept_id(concept_id):
            # Never write an unsafe path. The store validates ids at the API
            # boundary; this guards direct bundle callers too.
            from .ids import validate_concept_id

            validate_concept_id(concept_id)
        target = concept_file_path(root, concept_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(concept_to_frontmatter(concept), encoding="utf-8")

    if prune_unlisted:
        expected = {concept_file_path(root, c.id or "concepts/untitled") for c in bundle}
        for path in root.rglob(f"*{CONCEPT_SUFFIX}"):
            if path.name in _RESERVED_FILENAMES or path in expected:
                continue
            if any(part.startswith(".") for part in path.relative_to(root).parts):
                continue
            path.unlink(missing_ok=True)

    if write_index:
        _write_index_files(bundle, root)

    logger.debug("Wrote OKF bundle %s with %d concepts", root, len(bundle))
    return root


def _write_index_files(bundle: OkfBundle, root: Path) -> None:
    """Generate ``index.md`` for the root and every concept subdirectory (§8).

    Each index groups its directory's own concept files (links to files) and
    its immediate subdirectories (links to their ``index.md``). Descriptions
    come from each concept's frontmatter.
    """
    # Group concepts by the directory that directly holds them.
    by_directory: dict[tuple[str, ...], list[OkfConcept]] = {}
    for concept in bundle:
        concept_id = concept.id or "concepts/untitled"
        parts = concept_id.split("/")
        directory = tuple(parts[:-1])
        by_directory.setdefault(directory, []).append(concept)

    # Every directory that holds a concept, plus all ancestor directories, gets
    # an index so the tree is navigable at each level.
    directories: set[tuple[str, ...]] = {()}
    for directory in by_directory:
        for depth in range(len(directory) + 1):
            directories.add(directory[:depth])

    for directory in directories:
        target = root.joinpath(*directory, _INDEX_FILENAME)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            _render_index(
                directory,
                by_directory,
                is_root=not directory,
                metadata=bundle.metadata if not directory else None,
            ),
            encoding="utf-8",
        )


def _render_index(
    directory: tuple[str, ...],
    by_directory: dict[tuple[str, ...], list[OkfConcept]],
    *,
    is_root: bool,
    metadata: dict[str, Any] | None = None,
) -> str:
    concepts = sorted(by_directory.get(directory, []), key=lambda c: c.id or "")

    # Immediate child subdirectories (non-empty ones only).
    child_dirs = sorted(
        {
            d[len(directory)]
            for d in by_directory
            if len(d) > len(directory) and d[: len(directory)] == directory
        }
    )

    lines: list[str] = []
    if is_root:
        # OKF §8.1/§12: the root index.md MAY declare the targeted version and
        # bundle metadata. Preserve title/description/license from the bundle.
        lines.extend(["---", f'okf_version: "{_OKF_VERSION}"'])
        for key in _BUNDLE_METADATA_KEYS:
            value = (metadata or {}).get(key)
            if isinstance(value, str) and value.strip():
                # JSON strings are valid YAML double-quoted scalars.
                lines.append(f"{key}: {json.dumps(value)}")
        lines.extend(["---", ""])

    if child_dirs:
        lines.append("# Subdirectories")
        lines.append("")
        for name in child_dirs:
            child = (*directory, name)
            description = _directory_description(by_directory.get(child, []))
            suffix = f" - {description}" if description else ""
            lines.append(f"* [{name}]({name}/{_INDEX_FILENAME}){suffix}")
        lines.append("")

    if concepts:
        lines.append("# Concepts")
        lines.append("")
        for concept in concepts:
            filename = (concept.id or "concepts/untitled").split("/")[-1]
            title = concept.title or filename
            suffix = f" - {concept.description}" if concept.description else ""
            lines.append(f"* [{title}]({filename}{CONCEPT_SUFFIX}){suffix}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _directory_description(concepts: list[OkfConcept]) -> str | None:
    for concept in concepts:
        if concept.description:
            return concept.description
    return None
