from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

from kontext.map_data.paths import DataPaths
from kontext.map_data.publish import (
    PublishingError,
    compute_data_digest,
    level_asset_name,
    publish_assets,
)


def test_level_asset_names_use_flat_release_safe_names() -> None:
    assert level_asset_name("world", "admin0") == "world-admin0.topojson.gz"
    assert level_asset_name("au", "sa3") == "au-sa3.topojson.gz"


def test_publish_assets_writes_gzip_and_manifest(processed_world: DataPaths, manifest) -> None:
    paths = processed_world

    manifest_path = publish_assets(paths, manifest, map_data_version=2, source_codes=["world"])
    published = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert published["map_data_version"] == 2
    assert set(published["levels"].keys()) == {"world/admin0", "world/admin1"}

    admin0 = published["levels"]["world/admin0"]
    asset_path = manifest_path.parent / admin0["asset"]
    assert asset_path.name == "world-admin0.topojson.gz"
    gzipped = asset_path.read_bytes()
    # Deterministic gzip: recompressing the decompressed payload is byte-stable.
    raw = gzip.decompress(gzipped)
    assert gzip.compress(raw, mtime=0) == gzipped
    assert hashlib.sha256(gzipped).hexdigest() == admin0["sha256"]
    assert admin0["bytes"] == len(gzipped)
    assert admin0["feature_count"] == 1

    meta = json.loads(
        (paths.processed_level_dir("world", "admin0") / "index.meta.json").read_text(
            encoding="utf-8"
        )
    )
    assert admin0["etag"] == meta["etag"]
    assert admin0["source_version"] == meta["source_version"]

    digest_input = "\n".join(
        sorted(f"{key}:{entry['etag']}" for key, entry in published["levels"].items())
    ).encode("utf-8")
    assert published["digest"] == hashlib.sha256(digest_input).hexdigest()


def test_compute_data_digest_matches_published_digest(processed_world: DataPaths, manifest) -> None:
    paths = processed_world

    digest = compute_data_digest(paths, manifest, source_codes=["world"])
    manifest_path = publish_assets(paths, manifest, map_data_version=1, source_codes=["world"])
    published = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert digest == published["digest"]
    assert compute_data_digest(paths, manifest, source_codes=["world"]) == digest


def test_publish_assets_requires_version(processed_world: DataPaths, manifest) -> None:
    try:
        publish_assets(processed_world, manifest, map_data_version=0)
    except PublishingError as exc:
        assert "positive" in str(exc)
    else:
        raise AssertionError("Expected version validation to fail.")


def test_publish_assets_missing_build_fails(tmp_path: Path, manifest) -> None:
    try:
        publish_assets(DataPaths.from_root(tmp_path), manifest, map_data_version=1)
    except PublishingError as exc:
        assert "Run build" in str(exc)
    else:
        raise AssertionError("Expected missing artifacts to fail.")
