"""OKF reserved-file conformance validation (OKF v0.3 §8, §9).

Concept ``.md`` files are parsed by :func:`kontext.okf.load_bundle`, which
already tolerates and reports per-file problems as warnings per OKF v0.3
(non-concept files are skipped, unparseable concepts are reported). This module
checks the one thing loading does not: the structure of the reserved
``index.md`` and ``log.md`` files (§8, §9).

This is a report, not a gate: the spec is deliberately permissive, so callers
decide whether to reject an import or merely surface warnings.
``validate_bundle`` collects *all* issues rather than failing on the first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

#: Reserved filenames with defined structure (OKF §3.1).
_RESERVED_FILENAMES = frozenset({"index.md", "log.md"})

#: ``log.md`` date headings MUST use ISO 8601 ``YYYY-MM-DD`` (OKF §9).
_LOG_DATE_HEADING = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s*$")

#: Frontmatter delimiter (OKF §4).
_DELIMITER = "---"


@dataclass(frozen=True)
class ConformanceIssue:
    """A single conformance problem in a reserved structural file."""

    path: str
    message: str


@dataclass
class BundleConformance:
    """The result of validating a bundle's reserved files against OKF §8/§9."""

    issues: list[ConformanceIssue] = field(default_factory=list)

    @property
    def conformant(self) -> bool:
        return not self.issues


def validate_bundle(bundle_dir: str | Path) -> BundleConformance:
    """Validate a bundle's reserved files (``index.md``, ``log.md``)."""
    root = Path(bundle_dir)
    result = BundleConformance()

    if not root.is_dir():
        result.issues.append(ConformanceIssue(str(root), "Bundle directory not found"))
        return result

    for path in sorted(root.rglob("*.md")):
        if path.name not in _RESERVED_FILENAMES:
            continue
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        relative = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            result.issues.append(ConformanceIssue(relative, f"Unreadable: {exc}"))
            continue
        _validate_reserved(path, relative, text, is_root=path.parent == root, result=result)

    return result


def _validate_reserved(
    path: Path,
    relative: str,
    text: str,
    *,
    is_root: bool,
    result: BundleConformance,
) -> None:
    if path.name == "index.md":
        _validate_index(relative, text, is_root=is_root, result=result)
    elif path.name == "log.md":
        _validate_log(relative, text, result=result)


def _split_leading_frontmatter(text: str) -> tuple[str | None, str]:
    """Return ``(frontmatter, body)``; ``frontmatter`` is ``None`` if absent."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != _DELIMITER:
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == _DELIMITER:
            return "\n".join(lines[1:index]), "\n".join(lines[index + 1 :])
    # Unterminated block: treat the whole thing as body-less invalid frontmatter.
    return "\n".join(lines[1:]), ""


def _validate_index(relative: str, text: str, *, is_root: bool, result: BundleConformance) -> None:
    """OKF §8: index files carry no frontmatter, except root ``okf_version``."""
    frontmatter, _body = _split_leading_frontmatter(text)

    if frontmatter is not None:
        if not is_root:
            result.issues.append(
                ConformanceIssue(
                    relative,
                    "Only a bundle-root index.md may carry frontmatter (§8.1)",
                )
            )
        else:
            import yaml

            try:
                data = yaml.safe_load(frontmatter) or {}
            except yaml.YAMLError as exc:
                result.issues.append(
                    ConformanceIssue(relative, f"Unparseable index frontmatter: {exc}")
                )
                return
            # OKF v0.3 §8.1 defines okf_version, title, description, and
            # license for the bundle-root index. Extension keys (§4.1) such as
            # x-* are permitted at all levels.
            allowed = {"okf_version", "title", "description", "license"}
            unexpected = (
                {str(key) for key in data}
                - allowed
                - {key for key in data if str(key).startswith("x-")}
                if isinstance(data, dict)
                else set()
            )
            if not isinstance(data, dict) or unexpected:
                result.issues.append(
                    ConformanceIssue(
                        relative,
                        "Root index.md frontmatter may only contain okf_version, "
                        "title, description, license, or x-* extension keys (§8.1)",
                    )
                )

    # Body grouping under headings is a SHOULD (§8), not a hard rule, so it is
    # not reported as a conformance issue.


def _validate_log(relative: str, text: str, *, result: BundleConformance) -> None:
    """OKF §9: log date headings MUST be ISO 8601 ``YYYY-MM-DD``."""
    _, body = _split_leading_frontmatter(text)
    for line in body.splitlines():
        if line.startswith("## ") and not _LOG_DATE_HEADING.match(line):
            result.issues.append(
                ConformanceIssue(
                    relative,
                    f"log.md heading must be '## YYYY-MM-DD': {line.strip()!r}",
                )
            )
