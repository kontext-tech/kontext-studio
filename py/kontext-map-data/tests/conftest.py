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
        Path(__file__).resolve().parent / "fixtures" / "testing-fixture-sources.toml"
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


def _create_fixture_shapefiles(base_dir: Path) -> dict[str, Path]:
    base_path = base_dir / "fixture_base"
    _write_polygon_shapefile(
        base_path,
        fields=[("ID0", "C", 8), ("NAME0", "C", 50)],
        records=[{"ID0": "BASE", "NAME0": "Fixture Base"}],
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

    regions_path = base_dir / "fixture_regions"
    _write_polygon_shapefile(
        regions_path,
        fields=[("ID1", "C", 16), ("NAME1", "C", 50), ("PARENT1", "C", 16)],
        records=[
            {"ID1": "R1", "NAME1": "Region One", "PARENT1": "BASE"},
            {"ID1": "R2", "NAME1": "Region Two", "PARENT1": "BASE"},
            {"ID1": "R3", "NAME1": "Tiny Region", "PARENT1": "BASE"},
        ],
        polygons=[
            [[[145.0, -37.0], [151.0, -37.0], [151.0, -32.0], [145.0, -32.0], [145.0, -37.0]]],
            [[[145.0, -42.0], [151.0, -42.0], [151.0, -37.0], [145.0, -37.0], [145.0, -42.0]]],
            [
                [
                    [149.000001, -35.000001],
                    [149.000009, -35.000001],
                    [149.000009, -35.000009],
                    [149.000001, -35.000009],
                    [149.000001, -35.000001],
                ]
            ],
        ],
    )
    return {"base": base_path, "regions": regions_path}


@pytest.fixture
def processed_fixture(tmp_path: Path, manifest: Manifest) -> DataPaths:
    from kontext.map_data.processing import build_source

    paths = DataPaths.from_root(tmp_path)
    fixture_dir = paths.root / "fixture-shapefiles"
    for archive_key, base_path in _create_fixture_shapefiles(fixture_dir).items():
        staged_dir = paths.staged_archive_dir("fixture", archive_key)
        staged_dir.mkdir(parents=True, exist_ok=True)
        for suffix in (".shp", ".dbf", ".shx", ".prj"):
            (staged_dir / f"{base_path.name}{suffix}").write_bytes(
                base_path.with_suffix(suffix).read_bytes()
            )

    build_source(paths, manifest, "fixture")
    return paths
