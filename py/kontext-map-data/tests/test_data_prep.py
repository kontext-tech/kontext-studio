from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import shapefile
from pyproj import CRS

from kontext.map_data.acquisition import (
    AcquisitionError,
    _validate_checksum,
    build_plan,
    prepare_workspace,
    run_all_steps,
    sha256_for_file,
    stage_source,
)
from kontext.map_data.manifest import load_manifest
from kontext.map_data.models import ArchiveSpec
from kontext.map_data.paths import DataPaths
from kontext.map_data.processing import build_source


def _manifest_path() -> Path:
    return Path(__file__).resolve().parents[1] / "manifests" / "sources.toml"


def _world_manifest_path() -> Path:
    return Path(__file__).resolve().parent / "fixtures" / "testing-world-sources.toml"


def _write_polygon_shapefile(
    base_path: Path,
    *,
    fields: list[tuple[str, str, int]],
    records: list[dict[str, str]],
    polygons: list[list[list[list[float]]]],
) -> None:
    base_path.parent.mkdir(parents=True, exist_ok=True)
    writer = shapefile.Writer(str(base_path), shapeType=shapefile.POLYGON)
    with writer:
        for name, field_type, size in fields:
            # Writer.field is @functools.wraps'ed around DbfWriter.field, which
            # typeshed flattens into a callable whose first parameter is `self`.
            cast(Any, writer).field(name, field_type, size)
        for record, polygon in zip(records, polygons, strict=True):
            writer.poly(cast(Any, polygon))
            writer.record(*[record[name] for name, _, _ in fields])
    base_path.with_suffix(".prj").write_text(CRS.from_epsg(4326).to_wkt(), encoding="utf-8")


def _create_world_fixture_shapefiles(base_dir: Path) -> dict[str, Path]:
    admin0_path = base_dir / "ne_10m_admin_0_countries"
    _write_polygon_shapefile(
        admin0_path,
        fields=[("ISO_A3", "C", 8), ("NAME", "C", 50)],
        records=[{"ISO_A3": "AUS", "NAME": "Australia"}],
        polygons=[
            [
                [
                    [112.0, -44.0],
                    [120.0, -44.0],
                    [128.0, -44.0],
                    [136.0, -44.0],
                    [144.0, -44.0],
                    [154.0, -44.0],
                    [154.0, -36.0],
                    [154.0, -28.0],
                    [154.0, -20.0],
                    [154.0, -10.0],
                    [146.0, -10.0],
                    [138.0, -10.0],
                    [130.0, -10.0],
                    [122.0, -10.0],
                    [112.0, -10.0],
                    [112.0, -18.0],
                    [112.0, -26.0],
                    [112.0, -34.0],
                    [112.0, -44.0],
                ]
            ]
        ],
    )

    admin1_path = base_dir / "ne_10m_admin_1_states_provinces"
    _write_polygon_shapefile(
        admin1_path,
        fields=[("adm1_code", "C", 16), ("name", "C", 50), ("iso_a2", "C", 4)],
        records=[
            {"adm1_code": "AU-NSW", "name": "New South Wales", "iso_a2": "AU"},
            {"adm1_code": "AU-VIC", "name": "Victoria", "iso_a2": "AU"},
            {"adm1_code": "AU-TINY", "name": "Tiny Region", "iso_a2": "AU"},
            {"adm1_code": "AQ-X00", "name": "", "iso_a2": "-1"},
        ],
        polygons=[
            [[[145.0, -37.0], [151.0, -37.0], [151.0, -32.0], [145.0, -32.0], [145.0, -37.0]]],
            [[[145.0, -42.0], [151.0, -42.0], [151.0, -37.0], [145.0, -37.0], [145.0, -42.0]]],
            [
                [
                    [149.00001, -35.00001],
                    [149.00009, -35.00001],
                    [149.00009, -35.00009],
                    [149.00001, -35.00009],
                    [149.00001, -35.00001],
                ]
            ],
            [[[-180.0, -80.0], [-179.0, -80.0], [-179.0, -79.0], [-180.0, -79.0], [-180.0, -80.0]]],
        ],
    )

    return {"admin0": admin0_path, "admin1": admin1_path}


def _write_world_stage_fixture(paths: DataPaths) -> None:
    fixture_dir = paths.root / "fixture-shapefiles"
    shapefiles = _create_world_fixture_shapefiles(fixture_dir)
    for archive_key, base_path in shapefiles.items():
        staged_dir = paths.staged_archive_dir("world", archive_key)
        staged_dir.mkdir(parents=True, exist_ok=True)
        for suffix in (".shp", ".dbf", ".shx", ".prj"):
            (staged_dir / f"{base_path.name}{suffix}").write_bytes(
                base_path.with_suffix(suffix).read_bytes()
            )


def _write_world_download_archives(paths: DataPaths) -> None:
    downloads_dir = paths.downloads_dir("world")
    downloads_dir.mkdir(parents=True, exist_ok=True)
    fixture_dir = paths.root / "archive-fixtures"
    shapefiles = _create_world_fixture_shapefiles(fixture_dir)
    archive_filenames = {
        "admin0": "ne_10m_admin_0_countries.zip",
        "admin1": "ne_10m_admin_1_states_provinces.zip",
    }
    for archive_key, base_path in shapefiles.items():
        archive_path = downloads_dir / archive_filenames[archive_key]
        with zipfile.ZipFile(archive_path, "w") as bundle:
            for suffix in (".shp", ".dbf", ".shx", ".prj"):
                bundle.write(base_path.with_suffix(suffix), arcname=f"{base_path.name}{suffix}")


def test_manifest_loads_expected_sources() -> None:
    manifest = load_manifest(_manifest_path())

    assert manifest.contract.output_crs == "EPSG:4326"
    assert [source.code for source in manifest.sources] == ["au"]
    world_manifest = load_manifest(_world_manifest_path())
    assert [source.code for source in world_manifest.sources] == ["world"]


def test_prepare_workspace_creates_directories(tmp_path: Path) -> None:
    paths = DataPaths.from_root(tmp_path)

    prepare_workspace(paths)

    assert paths.raw.is_dir()
    assert paths.staged.is_dir()
    assert paths.processed.is_dir()


def test_stage_source_extracts_required_members(tmp_path: Path) -> None:
    manifest = load_manifest(_world_manifest_path())
    paths = DataPaths.from_root(tmp_path)
    downloads_dir = paths.downloads_dir("world")
    downloads_dir.mkdir(parents=True, exist_ok=True)
    archive_path = downloads_dir / "ne_10m_admin_0_countries.zip"

    with zipfile.ZipFile(archive_path, "w") as bundle:
        for suffix in ("shp", "dbf", "shx", "prj"):
            bundle.writestr(f"ne_10m_admin_0_countries.{suffix}", "fixture")
    second_archive = downloads_dir / "ne_10m_admin_1_states_provinces.zip"
    with zipfile.ZipFile(second_archive, "w") as bundle:
        for suffix in ("shp", "dbf", "shx", "prj"):
            bundle.writestr(f"ne_10m_admin_1_states_provinces.{suffix}", "fixture")

    staged = stage_source(paths, manifest, "world")

    assert len(staged) == 2
    assert (paths.staged_archive_dir("world", "admin0") / "ne_10m_admin_0_countries.shp").exists()


def test_stage_source_requires_downloaded_archive_for_au(tmp_path: Path) -> None:
    manifest = load_manifest(_manifest_path())
    paths = DataPaths.from_root(tmp_path)

    try:
        stage_source(paths, manifest, "au")
    except AcquisitionError as exc:
        assert "Run download first" in str(exc)
    else:
        raise AssertionError("Expected missing au archive error.")


def test_build_source_writes_topology_and_metadata(tmp_path: Path) -> None:
    manifest = load_manifest(_world_manifest_path())
    paths = DataPaths.from_root(tmp_path)
    _write_world_stage_fixture(paths)

    processed = build_source(paths, manifest, "world")
    admin0_payload = paths.processed_level_dir("world", "admin0") / "index.topojson"
    admin1_parent_payload = paths.processed_parent_dir("world", "admin1") / "AU.topojson"

    assert admin0_payload in processed
    assert admin1_parent_payload in processed

    topology = json.loads(admin0_payload.read_text(encoding="utf-8"))
    metadata = json.loads(admin0_payload.with_suffix(".meta.json").read_text(encoding="utf-8"))
    admin1_topology = json.loads(
        (paths.processed_level_dir("world", "admin1") / "index.topojson").read_text(
            encoding="utf-8"
        )
    )

    assert topology["type"] == "Topology"
    assert topology["transform"] == {
        "scale": [metadata["quantization_step"], metadata["quantization_step"]],
        "translate": [112.0, -44.0],
    }
    assert topology["objects"]["admin0"]["geometries"][0]["properties"]["kv_id"] == "AUS"
    assert all(isinstance(value, int) for value in topology["arcs"][0][0])
    assert all(isinstance(value, int) for value in topology["arcs"][0][1])
    assert metadata["source_version"] == "5.1.1"
    assert metadata["output_crs"] == "EPSG:4326"
    assert metadata["feature_count"] == 1
    assert metadata["etag"] == metadata["build_digest"]
    assert metadata["simplify_tolerance"] > 0
    assert metadata["quantization_step"] > 0
    assert metadata["payload_bytes"] < 400
    assert not (paths.processed_parent_dir("world", "admin1") / "-1.topojson").exists()
    assert len(admin1_topology["objects"]["admin1"]["geometries"]) == 2
    assert admin1_topology["transform"]["scale"] == [0.002, 0.002]
    assert len(admin1_topology["arcs"]) == 7
    assert any(
        arc_index < 0
        for arc_index in admin1_topology["objects"]["admin1"]["geometries"][1]["arcs"][0]
    )


def test_quantization_removes_collinear_points() -> None:
    coordinates = [
        [0.0, 0.0],
        [1.0, 0.0],
        [2.0, 0.0],
        [3.0, 0.0],
        [3.0, 1.0],
    ]

    from kontext.map_data.processing import _quantize_coordinate_sequence

    quantized = _quantize_coordinate_sequence(coordinates, 1.0)

    assert quantized == [[0.0, 0.0], [3.0, 0.0], [3.0, 1.0]]


def test_build_plan_includes_contract_and_source_fields(tmp_path: Path) -> None:
    manifest = load_manifest(_manifest_path())
    paths = DataPaths.from_root(tmp_path)

    plan = cast(dict[str, Any], build_plan(paths, manifest, "au"))
    levels = cast(list[Any], plan["levels"])
    first_level = cast(dict[str, Any], levels[0])
    target_contract = cast(dict[str, Any], first_level["target_contract"])
    source_fields = cast(dict[str, Any], first_level["source_fields"])

    assert plan["source"] == "au"
    assert target_contract["required_properties"] == [
        "kv_id",
        "kv_name",
        "kv_parent_id",
    ]
    assert source_fields["id"] == "STE_CODE21"


def test_build_plan_includes_lga_level() -> None:
    manifest = load_manifest(_manifest_path())
    plan = cast(dict[str, Any], build_plan(DataPaths.from_root(Path(".")), manifest, "au"))
    levels = cast(list[dict[str, Any]], plan["levels"])
    lga_level = next(level for level in levels if level["level"] == "lga")

    assert lga_level["archive"] == "LGA_2025_AUST_GDA2020.zip"
    assert cast(dict[str, Any], lga_level["source_fields"])["id"] == "LGA_CODE25"
    assert cast(dict[str, Any], lga_level["source_fields"])["parent_id"] == "STE_CODE21"


def test_validate_checksum_rejects_mismatch(tmp_path: Path) -> None:
    archive_path = tmp_path / "fixture.zip"
    archive_path.write_bytes(b"fixture")
    archive = ArchiveSpec(
        key="fixture",
        mode="manual",
        filename="fixture.zip",
        required_members=(),
        sha256="deadbeef",
    )

    try:
        _validate_checksum(archive_path, archive)
    except AcquisitionError as exc:
        assert "Checksum mismatch" in str(exc)
    else:
        raise AssertionError("Expected checksum validation to fail.")


def test_download_source_reuses_existing_valid_archive(tmp_path: Path) -> None:
    manifest = load_manifest(_world_manifest_path())
    source = manifest.get_source("world")
    downloads_dir = DataPaths.from_root(tmp_path).downloads_dir("world")
    _write_world_download_archives(DataPaths.from_root(tmp_path))
    rewritten_archives: list[ArchiveSpec] = []
    for archive in source.archives:
        archive_path = downloads_dir / archive.filename

        rewritten_archives.append(
            ArchiveSpec(
                key=archive.key,
                mode=archive.mode,
                filename=archive.filename,
                required_members=archive.required_members,
                url=archive.url,
                sha256=sha256_for_file(archive_path) if archive.key == "admin0" else archive.sha256,
                instructions=archive.instructions,
            )
        )

    with patch(
        "kontext.map_data.acquisition.urlopen", side_effect=AssertionError("should not download")
    ):
        result = run_all_steps(
            DataPaths.from_root(tmp_path),
            manifest=type(manifest)(
                contract=manifest.contract,
                sources=(
                    type(source)(
                        code=source.code,
                        provider=source.provider,
                        version=source.version,
                        description=source.description,
                        archives=tuple(rewritten_archives),
                        levels=source.levels,
                        manual_review_required=source.manual_review_required,
                    ),
                ),
            ),
            source_code="world",
        )

    assert result["source"] == "world"
    assert len(cast(list[Any], result["processed"])) == 3


def test_run_all_steps_returns_combined_summary(tmp_path: Path) -> None:
    manifest = load_manifest(_world_manifest_path())
    paths = DataPaths.from_root(tmp_path)
    _write_world_download_archives(paths)

    result = cast(dict[str, Any], run_all_steps(paths, manifest, "world"))

    assert result["source"] == "world"
    assert len(cast(list[Any], result["staged"])) == 2
    assert len(cast(list[Any], result["processed"])) == 3
    plan = cast(dict[str, Any], result["plan"])
    assert plan["provider"] == "Natural Earth"


def test_manifest_uses_verified_abs_download_archives() -> None:
    manifest = load_manifest(_manifest_path())
    source = manifest.get_source("au")

    assert source.manual_review_required is False
    assert [archive.key for archive in source.archives] == ["ste", "sa4", "sa3", "lga"]
    assert source.archives[0].url == (
        "https://www.abs.gov.au/statistics/standards/"
        "australian-statistical-geography-standard-asgs-edition-3/"
        "jul2021-jun2026/access-and-downloads/digital-boundary-files/"
        "STE_2021_AUST_SHP_GDA2020.zip"
    )
    assert source.archives[0].required_members == (
        "STE_2021_AUST_GDA2020.shp",
        "STE_2021_AUST_GDA2020.dbf",
        "STE_2021_AUST_GDA2020.shx",
        "STE_2021_AUST_GDA2020.prj",
    )
    assert source.archives[3].url == (
        "https://www.abs.gov.au/statistics/standards/"
        "australian-statistical-geography-standard-asgs-edition-3/"
        "jul2021-jun2026/access-and-downloads/digital-boundary-files/"
        "LGA_2025_AUST_GDA2020.zip"
    )
    assert source.archives[3].required_members == (
        "LGA_2025_AUST_GDA2020.shp",
        "LGA_2025_AUST_GDA2020.dbf",
        "LGA_2025_AUST_GDA2020.shx",
        "LGA_2025_AUST_GDA2020.prj",
    )
