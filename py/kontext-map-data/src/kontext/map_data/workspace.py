from __future__ import annotations

from pathlib import Path


def resolve_workspace_root(candidate: Path) -> Path:
    for root in (candidate, *candidate.parents):
        if (root / "pnpm-workspace.yaml").exists() or (root / ".git").exists():
            return root
    return candidate


def resolve_package_root(anchor: Path | None = None) -> Path:
    base_path = anchor or Path(__file__).resolve()
    for root in (base_path, *base_path.parents):
        if (root / "pyproject.toml").exists() and (root / "manifests" / "sources.toml").exists():
            return root
    raise RuntimeError("Could not resolve package root for kontext-map-data.")


def default_manifest_path(anchor: Path | None = None) -> Path:
    return resolve_package_root(anchor) / "manifests" / "sources.toml"
