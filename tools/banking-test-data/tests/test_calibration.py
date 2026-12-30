from __future__ import annotations

from banking_test_data.calibration import load_calibration


def test_calibration_manifest_is_valid_and_frozen() -> None:
    manifest = load_calibration()
    assert manifest.schema_version == "1.0.0"
    assert manifest.geo_edition == "ASGS_2026_ED4"
    assert len(manifest.targets) >= 4
    assert len(manifest.sources) >= 4
    ids = {target["target_id"] for target in manifest.targets}
    assert {"geo.sa3.count", "geo.sa2.count", "geo.sa1.count"} <= ids
    assert all("source" in target for target in manifest.targets)
