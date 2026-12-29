"""Published dependency metadata must match real source imports.

The Python *source* import graph is enforced by ``test_architecture_boundaries``,
but the *published* graph drifted silently for a long time: distributions
declared dependencies they never imported (``engine -> query``,
``execution -> runtime``) and imported dependencies they never declared
(``catalog -> jobs``). Wheels built outside the uv workspace failed to install
or import.

This test derives the real per-package import roots from ``src/kontext/<root>``
and compares them against the declared ``kontext-*`` dependencies, and checks
direct third-party imports against the declared distributions.

Rules:

- Every package imported from a package's source must be declared.
- Extra declared dependencies are allowed only for the composition roots
  (``kontext-api`` and ``kontext-studio``), which intentionally pin the full
  runtime graph for deployment.
- ``ALLOWED_IMPLICIT`` lists the *known* violations that are intentionally
  retained. Add a package there only with an inline justification.
- Direct third-party imports must be declared in ``dependencies`` or an
  optional extra; ``ALLOWED_IMPLICIT_THIRD_PARTY`` pins the intentional
  exceptions.
"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

#: Import roots that exist in source but are not (yet) declared dependencies.
#: Each entry must reference the plan item that will remove it.
ALLOWED_IMPLICIT: dict[str, set[str]] = {}

#: Packages that may declare dependencies they do not import directly
#: (composition roots pinning a deployable graph). Per AGENTS.md,
#: ``kontext-runtime`` and ``kontext-studio`` are the composition roots;
#: ``kontext-api`` is the hosted entrypoint with the same role.
COMPOSITION_ROOTS = {"kontext-api", "kontext-studio", "kontext-runtime"}

#: Import roots whose distribution name differs from the import name.
_IMPORT_TO_DISTRIBUTION = {
    "PIL": "pillow",
    "cv2": "opencv-python",
    "dateutil": "python-dateutil",
    "docstring_parser": "docstring-parser",
    "dotenv": "python-dotenv",
    "fitz": "pymupdf",
    "google": "google-genai",
    "jwt": "pyjwt",
    "pydantic_core": "pydantic-core",
    "pydantic_settings": "pydantic-settings",
    "pythonjsonlogger": "python-json-logger",
    "shapefile": "pyshp",
    "sklearn": "scikit-learn",
    "yaml": "pyyaml",
}

#: Third-party import roots that are intentionally not declared dependencies.
ALLOWED_IMPLICIT_THIRD_PARTY: dict[str, set[str]] = {
    # The kernel runs in a managed runtime venv that installs these; imports
    # are lazy and optional for the distribution itself.
    "kontext-kernel": {"matplotlib", "pandas", "pyarrow"},
    # pytest loads this plugin via the pytest11 entry point; pytest is test
    # tooling pinned in the root dev group, not a runtime dependency.
    "kontext-common": {"pytest"},
}

_IMPORT_ROOT_RE = re.compile(r"^\s*(?:from|import)\s+kontext\.([a-z_][a-z0-9_]*)", re.MULTILINE)


def _workspace_packages() -> dict[str, Path]:
    members = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["tool"]["uv"]["workspace"][
        "members"
    ]
    packages: dict[str, Path] = {}
    for member in members:
        package_dir = REPO_ROOT / member
        manifest = tomllib.loads((package_dir / "pyproject.toml").read_text())
        packages[manifest["project"]["name"]] = package_dir
    return packages


def _import_roots(package_dir: Path) -> set[str]:
    """First-path segments imported under ``kontext.*`` from package source."""
    roots: set[str] = set()
    for source in sorted((package_dir / "src").rglob("*.py")):
        text = source.read_text(errors="ignore")
        roots.update(_IMPORT_ROOT_RE.findall(text))
    return roots


def _own_root(package_dir: Path) -> str | None:
    """The importable root directory (``src/kontext/<root>``) of a package."""
    kontext_dir = package_dir / "src" / "kontext"
    if not kontext_dir.is_dir():
        return None
    roots = [
        child.name
        for child in sorted(kontext_dir.iterdir())
        if child.is_dir() and not child.name.startswith("_")
    ]
    return roots[0] if roots else None


def _declared_roots(
    packages: dict[str, Path],
) -> tuple[dict[str, set[str]], list[str]]:
    """Map every package to the import roots of its declared kontext deps."""
    dist_to_root = {
        dist: root for dist, pdir in packages.items() if (root := _own_root(pdir)) is not None
    }
    declared: dict[str, set[str]] = {}
    unknown: list[str] = []
    for dist_name, package_dir in packages.items():
        manifest = tomllib.loads((package_dir / "pyproject.toml").read_text())
        roots = set()
        for dep in manifest["project"].get("dependencies", []):
            base = dep.split("[")[0].strip()
            if not base.startswith("kontext-"):
                continue
            if base in dist_to_root:
                roots.add(dist_to_root[base])
            else:
                unknown.append(f"{dist_name}: declares unknown workspace dep {base!r}")
        declared[dist_name] = roots
    return declared, unknown


def test_declared_dependencies_match_source_imports() -> None:
    packages = _workspace_packages()
    declared, unknown = _declared_roots(packages)

    problems: list[str] = [*unknown]

    for dist_name in sorted(packages):
        package_dir = packages[dist_name]
        imported = _import_roots(package_dir)
        own_root = _own_root(package_dir)
        imported_roots = imported - ({own_root} if own_root else set())
        declared_roots = declared[dist_name]

        unexpected = imported_roots - declared_roots
        unexpected -= ALLOWED_IMPLICIT.get(dist_name, set())
        if unexpected:
            problems.append(f"{dist_name}: imports {sorted(unexpected)} without declaring them")

        extras = declared_roots - imported_roots
        if extras and dist_name not in COMPOSITION_ROOTS:
            problems.append(
                f"{dist_name}: declares {sorted(extras)} but never imports them; "
                f"only composition roots may pin the deployable graph"
            )

    assert not problems, "\n".join(problems)


def test_allowlisted_violations_are_exhaustive() -> None:
    """Keep the known-implicit list honest: entries must still be violated."""
    packages = _workspace_packages()
    declared, _ = _declared_roots(packages)

    stale: list[str] = []
    for dist_name, allowed in ALLOWED_IMPLICIT.items():
        still_missing = _import_roots(packages[dist_name]) - declared[dist_name]
        for root in allowed - still_missing:
            stale.append(f"{dist_name}: {root} is now declared; drop the entry")

    assert not stale, "\n".join(stale)


def _normalize_distribution(name: str) -> str:
    return name.lower().replace("_", "-")


def _distribution_for_import(root: str) -> str:
    return _normalize_distribution(_IMPORT_TO_DISTRIBUTION.get(root, root))


def _third_party_imports(package_dir: Path) -> set[str]:
    """Top-level non-stdlib, non-kontext import roots in package source."""
    roots: set[str] = set()
    stdlib = sys.stdlib_module_names
    for source in sorted((package_dir / "src").rglob("*.py")):
        try:
            tree = ast.parse(source.read_text(errors="ignore"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module] if node.level == 0 and node.module else []
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                if top != "kontext" and top not in stdlib:
                    roots.add(top)
    return roots


def _declared_distributions(package_dir: Path) -> set[str]:
    manifest = tomllib.loads((package_dir / "pyproject.toml").read_text())
    project = manifest["project"]
    requirement_lists = [project.get("dependencies", [])]
    requirement_lists.extend(project.get("optional-dependencies", {}).values())
    declared: set[str] = set()
    for requirements in requirement_lists:
        for requirement in requirements:
            name = re.match(r"[A-Za-z0-9_.-]+", requirement)
            if name:
                declared.add(_normalize_distribution(name.group(0)))
    return declared


def test_declared_third_party_dependencies_match_source_imports() -> None:
    packages = _workspace_packages()
    problems: list[str] = []
    for dist_name in sorted(packages):
        package_dir = packages[dist_name]
        declared = _declared_distributions(package_dir)
        missing = sorted(
            root
            for root in _third_party_imports(package_dir)
            if _distribution_for_import(root) not in declared
            and root not in ALLOWED_IMPLICIT_THIRD_PARTY.get(dist_name, set())
        )
        if missing:
            problems.append(f"{dist_name}: imports third-party {missing} without declaring them")
    assert not problems, "\n".join(problems)


def test_third_party_allowlist_is_exhaustive() -> None:
    """Keep the third-party allowlist honest: entries must still be needed."""
    packages = _workspace_packages()
    stale: list[str] = []
    for dist_name, allowed in ALLOWED_IMPLICIT_THIRD_PARTY.items():
        package_dir = packages[dist_name]
        declared = _declared_distributions(package_dir)
        imported = _third_party_imports(package_dir)
        for root in allowed:
            if _distribution_for_import(root) in declared or root not in imported:
                stale.append(f"{dist_name}: {root} is declared or unused; drop the entry")
    assert not stale, "\n".join(stale)
