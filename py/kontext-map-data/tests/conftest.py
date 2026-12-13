from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest
import shapefile
from pyproj import CRS

from kontext.map_data.manifest import Manifest, load_manifest
from kontext.map_data.paths import DataPaths


@pytest.fixture
def manifest() -> Manifest:
    return load_manifest(
        Path(__file__).resolve().parent / "fixtures" / "testing-world-sources.toml"
    )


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


def _create_world_shapefiles(base_dir: Path) -> dict[str, Path]:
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
    return {"admin0": admin0_path, "admin1": _create_admin1_shapefile(base_dir)}


def _create_admin1_shapefile(base_dir: Path) -> Path:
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
    return admin1_path


@pytest.fixture
def processed_world(tmp_path: Path, manifest: Manifest) -> DataPaths:
    from kontext.map_data.processing import build_source

    paths = DataPaths.from_root(tmp_path)
    fixture_dir = paths.root / "fixture-shapefiles"
    for archive_key, base_path in _create_world_shapefiles(fixture_dir).items():
        staged_dir = paths.staged_archive_dir("world", archive_key)
        staged_dir.mkdir(parents=True, exist_ok=True)
        for suffix in (".shp", ".dbf", ".shx", ".prj"):
            (staged_dir / f"{base_path.name}{suffix}").write_bytes(
                base_path.with_suffix(suffix).read_bytes()
            )

    build_source(paths, manifest, "world")
    return paths
