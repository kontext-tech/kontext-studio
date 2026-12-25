"""Concept id validation and path mapping.

OKF defines a concept id as the path of the concept's markdown file inside the
bundle, without the ``.md`` suffix (OKF §2). Kontext accepts ids from the API
and from imported bundles, and turns them into file paths inside the project's
``.okf`` directory, so every id must be a safe relative path:

* no leading or trailing ``/`` and no empty, ``.`` or ``..`` segments;
* segments start with a letter or digit and contain only letters, digits,
  ``.``, ``_`` and ``-`` (this also excludes whitespace, ``\\`` and ``:``);
* the final segment is not a reserved OKF filename stem (``index`` / ``log``),
  which would be skipped as structural files on reload;
* no ``.md`` suffix, because the store appends it.
"""

from __future__ import annotations

import re
from pathlib import Path

#: A single safe path segment. Deliberately case-preserving: OKF paths are
#: case-sensitive, and existing projects may use mixed-case folder names.
_SEGMENT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

#: Stem names that map to reserved structural files (OKF §3.1).
_RESERVED_STEMS = frozenset({"index", "log"})

#: Upper bound so a single concept id cannot exceed common filesystem limits.
_MAX_CONCEPT_ID_LENGTH = 200

#: File suffix for OKF concept files.
CONCEPT_SUFFIX = ".md"


def validate_concept_id(concept_id: str) -> str:
    """Return ``concept_id`` unchanged when it is a safe bundle path, else raise.

    Raises :class:`ValueError` with a message suitable for showing to a user.
    """
    if not isinstance(concept_id, str) or not concept_id:
        raise ValueError("Concept id must be a non-empty string")
    if len(concept_id) > _MAX_CONCEPT_ID_LENGTH:
        raise ValueError(f"Concept id is too long (maximum {_MAX_CONCEPT_ID_LENGTH} characters)")
    if concept_id.startswith("/") or concept_id.endswith("/"):
        raise ValueError("Concept id must be a relative path without leading or trailing '/'")

    parts = concept_id.split("/")
    for part in parts:
        if part in {"", ".", ".."}:
            raise ValueError("Concept id must not contain empty, '.' or '..' path segments")
        if not _SEGMENT_PATTERN.match(part):
            raise ValueError(
                "Concept id segments must start with a letter or digit and contain only "
                "letters, digits, '.', '_' or '-'"
            )

    last = parts[-1]
    if last.lower().endswith(CONCEPT_SUFFIX):
        raise ValueError("Concept id must not include the '.md' suffix")
    if last.lower() in _RESERVED_STEMS:
        raise ValueError("Concept id must not end with the reserved name 'index' or 'log'")
    return concept_id


def concept_file_path(root: Path, concept_id: str) -> Path:
    """Resolve a validated concept id to its markdown file path under ``root``."""
    validate_concept_id(concept_id)
    parts = concept_id.split("/")
    return root.joinpath(*parts[:-1]) / f"{parts[-1]}{CONCEPT_SUFFIX}"


def is_valid_concept_id(concept_id: str) -> bool:
    """Non-raising variant of :func:`validate_concept_id`."""
    try:
        validate_concept_id(concept_id)
    except ValueError:
        return False
    return True
