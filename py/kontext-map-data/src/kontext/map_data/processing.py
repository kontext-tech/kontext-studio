from __future__ import annotations

import hashlib
import itertools
import json
import shutil
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote

import shapefile
from pyproj import CRS, Transformer

from .models import ArchiveSpec, LevelSpec, Manifest, SourceSpec
from .paths import DataPaths

_SIMPLIFICATION_TOLERANCES: dict[tuple[str, str], float] = {
    ("world", "admin0"): 0.12,
    ("world", "admin1"): 0.08,
    ("au", "ste"): 0.025,
    ("au", "sa4"): 0.012,
    ("au", "sa3"): 0.008,
    ("au", "lga"): 0.004,
}

_QUANTIZATION_STEPS: dict[tuple[str, str], float] = {
    ("world", "admin0"): 0.005,
    ("world", "admin1"): 0.002,
    ("au", "ste"): 0.0015,
    ("au", "sa4"): 0.00075,
    ("au", "sa3"): 0.0005,
    ("au", "lga"): 0.0005,
}


class ProcessingError(RuntimeError):
    """Raised when staged spatial data cannot be transformed into processed outputs."""


@dataclass(frozen=True)
class ProcessedFeature:
    geometry: dict[str, Any]
    properties: dict[str, Any]


@dataclass(frozen=True)
class TopologyTransform:
    scale: tuple[float, float]
    translate: tuple[float, float]

    def to_json(self) -> dict[str, list[float]]:
        return {
            "scale": [self.scale[0], self.scale[1]],
            "translate": [self.translate[0], self.translate[1]],
        }


def build_source(paths: DataPaths, manifest: Manifest, source_code: str) -> list[Path]:
    source = manifest.get_source(source_code)
    processed_paths: list[Path] = []

    for level in source.levels:
        processed_paths.extend(_build_level(paths, manifest, source, level))

    return processed_paths


def _build_level(
    paths: DataPaths, manifest: Manifest, source: SourceSpec, level: LevelSpec
) -> list[Path]:
    archive = source.get_archive(level.archive_key)
    level_dir = paths.processed_level_dir(source.code, level.name)
    if level_dir.exists():
        shutil.rmtree(level_dir)
    level_dir.mkdir(parents=True, exist_ok=True)

    shapefile_path = _resolve_shapefile_path(
        paths.staged_archive_dir(source.code, archive.key), archive
    )
    features = _extract_features(shapefile_path, source, level)

    written_paths = [
        _write_artifact(
            level_dir / "index.topojson",
            source=source,
            level=level,
            parent_id=None,
            features=features,
            manifest=manifest,
        )
    ]

    if any(feature.properties["kv_parent_id"] is not None for feature in features):
        grouped: dict[str, list[ProcessedFeature]] = defaultdict(list)
        for feature in features:
            parent_id = feature.properties["kv_parent_id"]
            if parent_id is not None:
                grouped[str(parent_id)].append(feature)

        parent_dir = paths.processed_parent_dir(source.code, level.name)
        parent_dir.mkdir(parents=True, exist_ok=True)
        for parent_id, grouped_features in grouped.items():
            written_paths.append(
                _write_artifact(
                    parent_dir / f"{quote(parent_id, safe='')}.topojson",
                    source=source,
                    level=level,
                    parent_id=parent_id,
                    features=grouped_features,
                    manifest=manifest,
                )
            )

    return written_paths


def _resolve_shapefile_path(staged_dir: Path, archive: ArchiveSpec) -> Path:
    shp_members = [member for member in archive.required_members if member.endswith(".shp")]
    if shp_members:
        candidate = staged_dir / shp_members[0]
        if candidate.exists():
            return candidate

    shapefiles = sorted(staged_dir.glob("*.shp"))
    if len(shapefiles) == 1:
        return shapefiles[0]
    if not shapefiles:
        raise ProcessingError(f"No staged shapefile found in '{staged_dir}'.")
    raise ProcessingError(
        f"Multiple staged shapefiles found in '{staged_dir}'; cannot infer target."
    )


def _extract_features(
    shapefile_path: Path, source: SourceSpec, level: LevelSpec
) -> list[ProcessedFeature]:
    if not shapefile_path.exists():
        raise ProcessingError(f"Staged shapefile '{shapefile_path}' does not exist.")

    transformer = _build_transformer(shapefile_path)
    features: list[ProcessedFeature] = []

    reader = shapefile.Reader(str(shapefile_path))
    with reader:
        for shape_record in reader.iterShapeRecords():
            shape = shape_record.shape
            record_value = shape_record.record
            if shape is None or record_value is None:
                continue

            if shape.shapeType == shapefile.NULL:
                continue

            record = record_value.as_dict()
            if _should_skip_record(source, level, record):
                continue

            geometry = _optimize_geometry(
                _shape_to_geometry(shape, transformer),
                source,
                level,
            )
            if geometry is None:
                continue

            features.append(
                ProcessedFeature(
                    geometry=geometry,
                    properties={
                        "kv_id": _normalize_required_value(record, level.source_id_field),
                        "kv_name": _normalize_required_value(
                            record,
                            level.source_name_field,
                            fallback_fields=_fallback_name_fields(level.source_name_field),
                        ),
                        "kv_parent_id": _derive_parent_id(record, level),
                    },
                )
            )

    return features


def _should_skip_record(source: SourceSpec, level: LevelSpec, record: dict[str, Any]) -> bool:
    if source.code == "world" and level.name == "admin1":
        parent_field = level.source_parent_id_field or ""
        parent_id = str(record.get(parent_field, "")).strip()
        if parent_id in {"", "-1"}:
            return True

    return False


def _build_transformer(shapefile_path: Path) -> Transformer | None:
    prj_path = shapefile_path.with_suffix(".prj")
    if not prj_path.exists():
        return None

    source_wkt = prj_path.read_text(encoding="utf-8").strip()
    if not source_wkt:
        return None

    source_crs = CRS.from_wkt(source_wkt)
    target_crs = CRS.from_epsg(4326)
    if source_crs == target_crs:
        return None

    return Transformer.from_crs(source_crs, target_crs, always_xy=True)


def _optimize_geometry(
    geometry: dict[str, Any], source: SourceSpec, level: LevelSpec
) -> dict[str, Any] | None:
    simplified = _simplify_geometry(geometry, _simplification_tolerance(source.code, level.name))
    return _quantize_geometry(simplified, _quantization_step(source.code, level.name))


def _simplification_tolerance(source_code: str, level_name: str) -> float:
    return _SIMPLIFICATION_TOLERANCES.get((source_code, level_name), 0.001)


def _quantization_step(source_code: str, level_name: str) -> float:
    return _QUANTIZATION_STEPS.get((source_code, level_name), 0.0001)


def _normalize_required_value(
    record: dict[str, Any], field_name: str, fallback_fields: tuple[str, ...] = ()
) -> str:
    candidate_fields = (field_name, *fallback_fields)
    for candidate_field in candidate_fields:
        if candidate_field not in record:
            continue

        value = record[candidate_field]
        if value is None:
            continue

        normalized = str(value).strip()
        if normalized:
            return normalized

    fallback_message = ""
    if fallback_fields:
        fallback_message = f" or fallbacks {', '.join(fallback_fields)}"
    raise ProcessingError(
        f"Field '{field_name}'{fallback_message} cannot be resolved in staged shapefile record."
    )


def _fallback_name_fields(field_name: str) -> tuple[str, ...]:
    if field_name.lower() == "name":
        return ("name_en", "admin", "note", "gn_name")
    return ()


def _derive_parent_id(record: dict[str, Any], level: LevelSpec) -> str | None:
    if level.kv_parent_strategy == "none":
        return None
    if level.kv_parent_strategy == "constant":
        if not level.kv_parent_constant:
            raise ProcessingError(f"Level '{level.name}' is missing kv_parent_constant.")
        return level.kv_parent_constant
    if not level.source_parent_id_field:
        raise ProcessingError(f"Level '{level.name}' is missing source_parent_id_field.")
    return _normalize_required_value(record, level.source_parent_id_field)


def _simplify_geometry(geometry: dict[str, Any], tolerance: float) -> dict[str, Any]:
    geometry_type = geometry["type"]
    if geometry_type == "Point":
        return geometry
    if geometry_type == "MultiPoint":
        return geometry
    if geometry_type == "LineString":
        coordinates = cast(list[list[float]], geometry["coordinates"])
        return {
            "type": "LineString",
            "coordinates": _simplify_coordinate_sequence(coordinates, tolerance),
        }
    if geometry_type == "MultiLineString":
        coordinates = cast(list[list[list[float]]], geometry["coordinates"])
        return {
            "type": "MultiLineString",
            "coordinates": [_simplify_coordinate_sequence(line, tolerance) for line in coordinates],
        }
    if geometry_type == "Polygon":
        coordinates = cast(list[list[list[float]]], geometry["coordinates"])
        return {
            "type": "Polygon",
            "coordinates": [
                _simplify_coordinate_sequence(ring, tolerance, closed=True) for ring in coordinates
            ],
        }
    if geometry_type == "MultiPolygon":
        coordinates = cast(list[list[list[list[float]]]], geometry["coordinates"])
        return {
            "type": "MultiPolygon",
            "coordinates": [
                [_simplify_coordinate_sequence(ring, tolerance, closed=True) for ring in polygon]
                for polygon in coordinates
            ],
        }
    return geometry


def _quantize_geometry(
    geometry: dict[str, Any], step: float, decimals: int | None = None
) -> dict[str, Any] | None:
    geometry_type = geometry["type"]
    if decimals is None:
        decimals = _step_decimals(step)
    if geometry_type == "Point":
        coordinates = cast(list[float], geometry["coordinates"])
        return {
            "type": "Point",
            "coordinates": _quantize_point(coordinates, step, decimals),
        }
    if geometry_type == "MultiPoint":
        coordinates = cast(list[list[float]], geometry["coordinates"])
        return {
            "type": "MultiPoint",
            "coordinates": [_quantize_point(point, step, decimals) for point in coordinates],
        }
    if geometry_type == "LineString":
        coordinates = cast(list[list[float]], geometry["coordinates"])
        quantized = _quantize_coordinate_sequence(coordinates, step, decimals=decimals)
        if len(quantized) < 2:
            return None
        return {
            "type": "LineString",
            "coordinates": quantized,
        }
    if geometry_type == "MultiLineString":
        coordinates = cast(list[list[list[float]]], geometry["coordinates"])
        valid_lines = [
            line
            for line in (
                _quantize_coordinate_sequence(raw_line, step, decimals=decimals)
                for raw_line in coordinates
            )
            if len(line) >= 2
        ]
        if not valid_lines:
            return None
        return {
            "type": "MultiLineString",
            "coordinates": valid_lines,
        }
    if geometry_type == "Polygon":
        coordinates = cast(list[list[list[float]]], geometry["coordinates"])
        valid_rings = [
            ring
            for ring in (
                _quantize_coordinate_sequence(raw_ring, step, closed=True, decimals=decimals)
                for raw_ring in coordinates
            )
            if _is_valid_ring(ring)
        ]
        if not valid_rings:
            return None
        return {
            "type": "Polygon",
            "coordinates": valid_rings,
        }
    if geometry_type == "MultiPolygon":
        coordinates = cast(list[list[list[list[float]]]], geometry["coordinates"])
        valid_polygons: list[list[list[list[float]]]] = []
        for polygon in coordinates:
            valid_rings = [
                ring
                for ring in (
                    _quantize_coordinate_sequence(raw_ring, step, closed=True, decimals=decimals)
                    for raw_ring in polygon
                )
                if _is_valid_ring(ring)
            ]
            if valid_rings:
                valid_polygons.append(valid_rings)

        if not valid_polygons:
            return None
        return {
            "type": "MultiPolygon",
            "coordinates": valid_polygons,
        }
    return geometry


def _shape_to_geometry(shape: shapefile.Shape, transformer: Transformer | None) -> dict[str, Any]:
    shape_type = shape.shapeType

    if shape_type in {shapefile.POINT, shapefile.POINTM, shapefile.POINTZ}:
        return {"type": "Point", "coordinates": _transform_point(shape.points[0], transformer)}

    if shape_type in {shapefile.MULTIPOINT, shapefile.MULTIPOINTM, shapefile.MULTIPOINTZ}:
        return {
            "type": "MultiPoint",
            "coordinates": [_transform_point(point, transformer) for point in shape.points],
        }

    if shape_type in {shapefile.POLYLINE, shapefile.POLYLINEM, shapefile.POLYLINEZ}:
        parts = _split_parts(shape, transformer)
        if len(parts) == 1:
            return {"type": "LineString", "coordinates": parts[0]}
        return {"type": "MultiLineString", "coordinates": parts}

    if shape_type in {shapefile.POLYGON, shapefile.POLYGONM, shapefile.POLYGONZ}:
        parts = _split_parts(shape, transformer)
        polygons = _group_polygon_rings(parts)
        if len(polygons) == 1:
            return {"type": "Polygon", "coordinates": polygons[0]}
        return {"type": "MultiPolygon", "coordinates": polygons}

    raise ProcessingError(f"Unsupported shapefile geometry type '{shape_type}'.")


def _split_parts(
    shape: shapefile.Shape, transformer: Transformer | None
) -> list[list[list[float]]]:
    part_indexes = [*shape.parts, len(shape.points)]
    parts: list[list[list[float]]] = []
    for start, end in itertools.pairwise(part_indexes):
        coordinates = [_transform_point(point, transformer) for point in shape.points[start:end]]
        parts.append(coordinates)
    return parts


def _transform_point(point: Sequence[float | None], transformer: Transformer | None) -> list[float]:
    x = float(point[0] or 0.0)
    y = float(point[1] or 0.0)
    if transformer is not None:
        x, y = transformer.transform(x, y)
    return [round(float(x), 6), round(float(y), 6)]


def _simplify_coordinate_sequence(
    coordinates: list[list[float]], tolerance: float, closed: bool = False
) -> list[list[float]]:
    if len(coordinates) < 3:
        return coordinates

    working = coordinates[:-1] if closed and coordinates[0] == coordinates[-1] else coordinates[:]
    if len(working) < 3:
        return coordinates

    kept_indexes = _rdp_keep_indexes(working, tolerance)
    simplified = [working[index] for index in kept_indexes]

    if closed:
        if simplified[0] != simplified[-1]:
            simplified.append(simplified[0])
        while len(simplified) < 4:
            simplified.insert(-1, working[min(len(simplified) - 1, len(working) - 1)])

    return simplified


def _rdp_keep_indexes(coordinates: list[list[float]], tolerance: float) -> list[int]:
    if len(coordinates) <= 2:
        return list(range(len(coordinates)))

    keep = {0, len(coordinates) - 1}
    stack = [(0, len(coordinates) - 1)]

    while stack:
        start_index, end_index = stack.pop()
        max_distance = 0.0
        max_index: int | None = None
        for index in range(start_index + 1, end_index):
            distance = _perpendicular_distance(
                coordinates[index], coordinates[start_index], coordinates[end_index]
            )
            if distance > max_distance:
                max_distance = distance
                max_index = index

        if max_index is not None and max_distance > tolerance:
            keep.add(max_index)
            stack.append((start_index, max_index))
            stack.append((max_index, end_index))

    return sorted(keep)


def _perpendicular_distance(point: list[float], start: list[float], end: list[float]) -> float:
    if start == end:
        return ((point[0] - start[0]) ** 2 + (point[1] - start[1]) ** 2) ** 0.5

    numerator = abs(
        (end[1] - start[1]) * point[0]
        - (end[0] - start[0]) * point[1]
        + end[0] * start[1]
        - end[1] * start[0]
    )
    denominator = ((end[1] - start[1]) ** 2 + (end[0] - start[0]) ** 2) ** 0.5
    return numerator / denominator


def _quantize_coordinate_sequence(
    coordinates: list[list[float]],
    step: float,
    closed: bool = False,
    decimals: int | None = None,
) -> list[list[float]]:
    quantized = [_quantize_point(point, step, decimals) for point in coordinates]
    deduped = _dedupe_consecutive_points(quantized)
    cleaned = _remove_collinear_points(deduped, closed=closed)

    if not cleaned:
        return []

    if closed:
        unique_points = (
            cleaned[:-1] if len(cleaned) > 1 and cleaned[0] == cleaned[-1] else cleaned[:]
        )
        if len({tuple(point) for point in unique_points}) < 3:
            return []
        if cleaned[0] != cleaned[-1]:
            cleaned.append(cleaned[0])

        return cleaned

    if len(cleaned) < 2:
        return []

    return cleaned


def _is_valid_ring(coordinates: list[list[float]]) -> bool:
    if len(coordinates) < 4:
        return False
    if coordinates[0] != coordinates[-1]:
        return False
    return len({tuple(point) for point in coordinates[:-1]}) >= 3


def _dedupe_consecutive_points(coordinates: list[list[float]]) -> list[list[float]]:
    deduped: list[list[float]] = []
    for point in coordinates:
        if not deduped or point != deduped[-1]:
            deduped.append(point)
    return deduped


def _remove_collinear_points(
    coordinates: list[list[float]], closed: bool = False
) -> list[list[float]]:
    if len(coordinates) < 3:
        return coordinates

    if not closed:
        reduced = coordinates[:]
        changed = True
        while changed and len(reduced) >= 3:
            changed = False
            next_reduced = [reduced[0]]
            for index in range(1, len(reduced) - 1):
                if _is_collinear_triplet(reduced[index - 1], reduced[index], reduced[index + 1]):
                    changed = True
                    continue
                next_reduced.append(reduced[index])
            next_reduced.append(reduced[-1])
            reduced = next_reduced
        return reduced

    working = coordinates[:-1] if coordinates[0] == coordinates[-1] else coordinates[:]
    if len(working) < 3:
        return coordinates

    reduced = working[:]
    changed = True
    while changed and len(reduced) >= 3:
        changed = False
        next_reduced: list[list[float]] = []
        for index, point in enumerate(reduced):
            previous = reduced[index - 1]
            following = reduced[(index + 1) % len(reduced)]
            if _is_collinear_triplet(previous, point, following):
                changed = True
                continue
            next_reduced.append(point)
        reduced = next_reduced

    if len(reduced) < 3:
        return []

    reduced.append(reduced[0])
    return reduced


def _is_collinear_triplet(start: list[float], middle: list[float], end: list[float]) -> bool:
    if start == middle or middle == end:
        return True

    cross_product = (middle[0] - start[0]) * (end[1] - start[1]) - (middle[1] - start[1]) * (
        end[0] - start[0]
    )
    if abs(cross_product) > 1e-9:
        return False

    return min(start[0], end[0]) <= middle[0] <= max(start[0], end[0]) and min(
        start[1], end[1]
    ) <= middle[1] <= max(start[1], end[1])


def _quantize_point(point: list[float], step: float, decimals: int | None = None) -> list[float]:
    if decimals is None:
        decimals = _step_decimals(step)
    return [
        round(round(point[0] / step) * step, decimals),
        round(round(point[1] / step) * step, decimals),
    ]


def _step_decimals(step: float) -> int:
    rendered = f"{step:.10f}".rstrip("0")
    if "." not in rendered:
        return 0
    return len(rendered.split(".", maxsplit=1)[1])


def _group_polygon_rings(rings: list[list[list[float]]]) -> list[list[list[list[float]]]]:
    polygons: list[list[list[list[float]]]] = []
    current: list[list[list[float]]] | None = None

    for ring in rings:
        if _is_outer_ring(ring) or current is None:
            if current is not None:
                polygons.append(current)
            current = [ring]
        else:
            current.append(ring)

    if current is not None:
        polygons.append(current)
    return polygons


def _is_outer_ring(ring: list[list[float]]) -> bool:
    return _signed_area(ring) <= 0


def _signed_area(ring: list[list[float]]) -> float:
    area = 0.0
    for point, next_point in zip(ring, ring[1:] + ring[:1], strict=False):
        area += point[0] * next_point[1] - next_point[0] * point[1]
    return area / 2.0


def _write_artifact(
    payload_path: Path,
    *,
    source: SourceSpec,
    level: LevelSpec,
    parent_id: str | None,
    features: list[ProcessedFeature],
    manifest: Manifest,
) -> Path:
    payload_path.parent.mkdir(parents=True, exist_ok=True)
    quantization_step = _quantization_step(source.code, level.name)
    topology = _build_topology(level.name, features, quantization_step)
    payload_bytes = json.dumps(topology, sort_keys=True, separators=(",", ":")).encode("utf-8")
    etag = hashlib.sha256(payload_bytes).hexdigest()
    metadata = {
        "etag": etag,
        "build_digest": etag,
        "source": source.code,
        "source_version": source.version,
        "provider": source.provider,
        "level": level.name,
        "parent_id": parent_id,
        "feature_count": len(features),
        "output_crs": manifest.contract.output_crs,
        "contract_schema_version": manifest.contract.schema_version,
        "simplify_tolerance": _simplification_tolerance(source.code, level.name),
        "quantization_step": quantization_step,
        "payload_bytes": len(payload_bytes),
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }

    payload_path.write_bytes(payload_bytes)
    payload_path.with_suffix(".meta.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return payload_path


def _build_topology(
    level_name: str, features: list[ProcessedFeature], quantization_step: float
) -> dict[str, Any]:
    bounds: list[float] | None = None
    for feature in features:
        bounds = _merge_bounds(bounds, _geometry_bounds(feature.geometry))

    transform = _build_topology_transform(bounds, quantization_step)
    arcs: list[list[list[int]]] = []
    arc_indexes: dict[tuple[tuple[int, int], ...], int] = {}
    geometries: list[dict[str, Any]] = []

    for feature in features:
        geometry, geometry_bounds = _to_topology_geometry(
            feature.geometry,
            arcs,
            arc_indexes,
            transform,
        )
        geometry["properties"] = feature.properties
        geometries.append(geometry)
        bounds = _merge_bounds(bounds, geometry_bounds)

    topology: dict[str, Any] = {
        "type": "Topology",
        "objects": {
            level_name: {
                "type": "GeometryCollection",
                "geometries": geometries,
            }
        },
        "arcs": arcs,
    }
    if transform is not None:
        topology["transform"] = transform.to_json()
    if bounds is not None:
        topology["bbox"] = bounds
    return topology


def _to_topology_geometry(
    geometry: dict[str, Any],
    arcs: list[list[list[int]]],
    arc_indexes: dict[tuple[tuple[int, int], ...], int],
    transform: TopologyTransform | None,
) -> tuple[dict[str, Any], list[float] | None]:
    geometry_type = geometry["type"]

    if geometry_type == "Point":
        coordinates = cast(list[float], geometry["coordinates"])
        return {
            "type": "Point",
            "coordinates": _topology_point(coordinates, transform),
        }, _coordinates_bounds([coordinates])

    if geometry_type == "MultiPoint":
        coordinates = cast(list[list[float]], geometry["coordinates"])
        return {
            "type": "MultiPoint",
            "coordinates": [_topology_point(point, transform) for point in coordinates],
        }, _coordinates_bounds(coordinates)

    if geometry_type == "LineString":
        coordinates = cast(list[list[float]], geometry["coordinates"])
        return {
            "type": "LineString",
            "arcs": _add_arc_sequence(arcs, coordinates, arc_indexes, transform),
        }, _coordinates_bounds(coordinates)

    if geometry_type == "MultiLineString":
        coordinates = cast(list[list[list[float]]], geometry["coordinates"])
        return {
            "type": "MultiLineString",
            "arcs": [_add_arc_sequence(arcs, line, arc_indexes, transform) for line in coordinates],
        }, _nested_bounds(coordinates)

    if geometry_type == "Polygon":
        coordinates = cast(list[list[list[float]]], geometry["coordinates"])
        polygon_arcs = [
            _add_arc_sequence(arcs, ring, arc_indexes, transform) for ring in coordinates
        ]
        return {"type": "Polygon", "arcs": polygon_arcs}, _nested_bounds(coordinates)

    if geometry_type == "MultiPolygon":
        coordinates = cast(list[list[list[list[float]]]], geometry["coordinates"])
        multipolygon_arcs = [
            [_add_arc_sequence(arcs, ring, arc_indexes, transform) for ring in polygon]
            for polygon in coordinates
        ]
        return {"type": "MultiPolygon", "arcs": multipolygon_arcs}, _nested_bounds(coordinates)

    raise ProcessingError(f"Unsupported geometry type '{geometry_type}'.")


def _add_arc_sequence(
    arcs: list[list[list[int]]],
    coordinates: list[list[float]],
    arc_indexes: dict[tuple[tuple[int, int], ...], int],
    transform: TopologyTransform | None,
) -> list[int]:
    return [
        _add_arc(arcs, [start, end], arc_indexes, transform)
        for start, end in itertools.pairwise(coordinates)
    ]


def _add_arc(
    arcs: list[list[list[int]]],
    coordinates: list[list[float]],
    arc_indexes: dict[tuple[tuple[int, int], ...], int],
    transform: TopologyTransform | None,
) -> int:
    quantized = cast(list[list[int]], [_topology_point(point, transform) for point in coordinates])
    key = tuple((point[0], point[1]) for point in quantized)
    if key in arc_indexes:
        return arc_indexes[key]

    encoded = _delta_encode_arc(quantized)
    arcs.append(encoded)
    index = len(arcs) - 1
    arc_indexes[key] = index
    arc_indexes[tuple(reversed(key))] = -index - 1
    return index


def _delta_encode_arc(coordinates: list[list[int]]) -> list[list[int]]:
    deltas: list[list[int]] = []
    previous: list[int] | None = None
    for point in coordinates:
        if previous is None:
            deltas.append(point)
        else:
            deltas.append([point[0] - previous[0], point[1] - previous[1]])
        previous = point
    return deltas


def _topology_point(
    point: list[float], transform: TopologyTransform | None
) -> list[int] | list[float]:
    if transform is None:
        return point

    return [
        round((point[0] - transform.translate[0]) / transform.scale[0]),
        round((point[1] - transform.translate[1]) / transform.scale[1]),
    ]


def _build_topology_transform(
    bounds: list[float] | None, quantization_step: float
) -> TopologyTransform | None:
    if bounds is None:
        return None

    return TopologyTransform(
        scale=(quantization_step, quantization_step),
        translate=(bounds[0], bounds[1]),
    )


def _geometry_bounds(geometry: dict[str, Any]) -> list[float] | None:
    geometry_type = geometry["type"]
    if geometry_type == "Point":
        return _coordinates_bounds([cast(list[float], geometry["coordinates"])])
    if geometry_type == "MultiPoint":
        return _coordinates_bounds(cast(list[list[float]], geometry["coordinates"]))
    return _nested_bounds(cast(list[Any], geometry["coordinates"]))


def _coordinates_bounds(coordinates: list[list[float]]) -> list[float] | None:
    if not coordinates:
        return None
    xs = [coordinate[0] for coordinate in coordinates]
    ys = [coordinate[1] for coordinate in coordinates]
    return [min(xs), min(ys), max(xs), max(ys)]


def _nested_bounds(nested_coordinates: list[Any]) -> list[float] | None:
    bounds: list[float] | None = None
    for coordinates in nested_coordinates:
        if (
            coordinates
            and isinstance(coordinates[0], list)
            and coordinates
            and coordinates[0]
            and isinstance(coordinates[0][0], (int, float))
        ):
            coordinate_bounds = _coordinates_bounds(coordinates)
        else:
            coordinate_bounds = _nested_bounds(coordinates)
        bounds = _merge_bounds(bounds, coordinate_bounds)
    return bounds


def _merge_bounds(bounds: list[float] | None, candidate: list[float] | None) -> list[float] | None:
    if candidate is None:
        return bounds
    if bounds is None:
        return candidate
    return [
        min(bounds[0], candidate[0]),
        min(bounds[1], candidate[1]),
        max(bounds[2], candidate[2]),
        max(bounds[3], candidate[3]),
    ]
