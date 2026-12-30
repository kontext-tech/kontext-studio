"""Load and validate the calibration manifest and source register."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

CALIBRATION_DIR = Path(__file__).resolve().parents[1] / "calibration"

REQUIRED_TARGET_FIELDS = {
    "target_id",
    "metric",
    "grain",
    "dimensions",
    "profiles",
    "role",
    "target",
    "tolerance",
    "minimum_sample",
    "source",
    "quality",
    "test",
    "rationale",
}
REQUIRED_SOURCE_FIELDS = {
    "source_id",
    "publisher",
    "dataset",
    "reference_period",
    "url",
    "license",
    "version",
}


@dataclass(frozen=True)
class CalibrationManifest:
    schema_version: str
    geo_edition: str
    targets: tuple[dict[str, object], ...]
    sources: tuple[dict[str, object], ...]


def load_calibration(calibration_dir: Path = CALIBRATION_DIR) -> CalibrationManifest:
    targets_doc = json.loads((calibration_dir / "targets.json").read_text(encoding="utf-8"))
    sources_doc = json.loads((calibration_dir / "source-register.json").read_text(encoding="utf-8"))
    targets = targets_doc["targets"]
    sources = sources_doc["sources"]
    source_ids = _validate_sources(sources)
    _validate_targets(targets, source_ids)
    return CalibrationManifest(
        schema_version=str(targets_doc["schema_version"]),
        geo_edition=str(targets_doc["geo_edition"]),
        targets=tuple(targets),
        sources=tuple(sources),
    )


def _validate_sources(sources: list[dict[str, object]]) -> set[str]:
    if not sources:
        raise ValueError("calibration source register must not be empty")
    seen: set[str] = set()
    for source in sources:
        missing = REQUIRED_SOURCE_FIELDS - set(source)
        if missing:
            raise ValueError(f"calibration source missing fields: {sorted(missing)}")
        source_id = str(source["source_id"])
        if source_id in seen:
            raise ValueError(f"duplicate source_id: {source_id}")
        seen.add(source_id)
    return seen


def _validate_targets(targets: list[dict[str, object]], source_ids: set[str]) -> None:
    if not targets:
        raise ValueError("calibration targets must not be empty")
    seen: set[str] = set()
    for target in targets:
        missing = REQUIRED_TARGET_FIELDS - set(target)
        if missing:
            raise ValueError(f"target missing fields: {sorted(missing)}")
        target_id = str(target["target_id"])
        if target_id in seen:
            raise ValueError(f"duplicate target_id: {target_id}")
        seen.add(target_id)
        if target["role"] not in {"calibrating", "validation_only"}:
            raise ValueError(f"invalid target role: {target['role']}")
        source = target["source"]
        if not isinstance(source, dict) or not REQUIRED_SOURCE_FIELDS.issubset(source):
            raise ValueError(f"{target_id}: source provenance is incomplete")
        if str(source["source_id"]) not in source_ids:
            raise ValueError(f"{target_id}: unknown calibration source_id")
        bounds = target["target"]
        if not isinstance(bounds, dict) or "min" not in bounds or "max" not in bounds:
            raise ValueError(f"{target_id}: target must have min and max")
        if float(bounds["min"]) > float(bounds["max"]):
            raise ValueError(f"{target_id}: target min exceeds max")
