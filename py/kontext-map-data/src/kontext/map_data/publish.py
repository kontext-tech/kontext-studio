from __future__ import annotations

import gzip
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from .manifest import Manifest
from .paths import DataPaths

PUBLISH_DIR_NAME = "publish"
MANIFEST_FILENAME = "manifest.json"


class PublishingError(RuntimeError):
    """Raised when map data cannot be packaged into release assets."""


@dataclass(frozen=True)
class LevelPublication:
    key: str
    asset: str
    sha256: str
    bytes: int
    etag: str
    source_version: str
    feature_count: int


def level_asset_name(source_code: str, level_name: str) -> str:
    return f"{source_code}-{level_name}.topojson.gz"


def _load_level_metadata(level_dir: Path) -> tuple[bytes, dict[str, object]]:
    payload_path = level_dir / "index.topojson"
    meta_path = level_dir / "index.meta.json"
    if not payload_path.exists() or not meta_path.exists():
        raise PublishingError(
            f"Missing processed artifacts in '{level_dir}'. Run build/run-all first."
        )
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    return payload_path.read_bytes(), metadata


def compute_data_digest(
    paths: DataPaths, manifest: Manifest, source_codes: list[str] | None = None
) -> str:
    """Stable aggregate digest over per-level etags; matches published manifest."""
    sources = (
        [manifest.get_source(code) for code in source_codes]
        if source_codes
        else list(manifest.sources)
    )
    entries: list[str] = []
    for source in sources:
        for level in source.levels:
            level_dir = paths.processed_level_dir(source.code, level.name)
            meta_path = level_dir / "index.meta.json"
            if not meta_path.exists():
                raise PublishingError(f"Missing meta file for '{source.code}/{level.name}'.")
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            entries.append(f"{source.code}/{level.name}:{metadata['etag']}")
    digest_input = "\n".join(sorted(entries)).encode("utf-8")
    return hashlib.sha256(digest_input).hexdigest()


def publish_assets(
    paths: DataPaths,
    manifest: Manifest,
    map_data_version: int,
    source_codes: list[str] | None = None,
) -> Path:
    """Write gzipped topology assets plus the release manifest.

    Publishes only per-level `index.topojson` payloads (parents/* is out of
    scope for map-data releases). Asset bytes are deterministically gzipped
    (mtime=0) so their sha256 is stable for change detection.
    """
    if map_data_version < 1:
        raise PublishingError("map_data_version must be a positive integer.")

    selected = (
        [manifest.get_source(code) for code in source_codes]
        if source_codes
        else list(manifest.sources)
    )

    publish_dir = paths.data / PUBLISH_DIR_NAME
    publish_dir.mkdir(parents=True, exist_ok=True)

    levels: dict[str, dict[str, object]] = {}
    for source in selected:
        for level in source.levels:
            payload_bytes, metadata = _load_level_metadata(
                paths.processed_level_dir(source.code, level.name)
            )
            gzipped = gzip.compress(payload_bytes, mtime=0)
            asset_name = level_asset_name(source.code, level.name)
            asset_path = publish_dir / asset_name
            asset_path.write_bytes(gzipped)
            levels[f"{source.code}/{level.name}"] = {
                "asset": asset_name,
                "sha256": hashlib.sha256(gzipped).hexdigest(),
                "bytes": len(gzipped),
                "etag": metadata["etag"],
                "source_version": metadata["source_version"],
                "feature_count": metadata["feature_count"],
            }

    digest_input = "\n".join(
        sorted(f"{key}:{entry['etag']}" for key, entry in levels.items())
    ).encode("utf-8")
    release_manifest = {
        "map_data_version": map_data_version,
        "digest": hashlib.sha256(digest_input).hexdigest(),
        "levels": levels,
    }
    manifest_path = publish_dir / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(release_manifest, indent=2), encoding="utf-8")
    return manifest_path
