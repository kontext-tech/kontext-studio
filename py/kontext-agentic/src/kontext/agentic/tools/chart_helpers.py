"""Shared helpers for flat chart configuration parsing and validation."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from kontext.schema import (
    AreaChartConfig,
    BarChartConfig,
    BoxChartConfig,
    ChartConfig,
    ChartDocument,
    ColumnChartConfig,
    DataTableSummary,
    DualAxesChartConfig,
    FunnelChartConfig,
    HeatmapChartConfig,
    HistogramChartConfig,
    LineChartConfig,
    MapChartConfig,
    PieChartConfig,
    RadarChartConfig,
    ScatterChartConfig,
)

FLAT_CHART_TYPE_KEYS = (
    "line, bar, column, area, pie, scatter, dualAxes, funnel, heatmap, histogram, box, radar, map"
)

_CHART_CONFIG_VARIANTS: dict[str, type[Any]] = {
    "line": LineChartConfig,
    "bar": BarChartConfig,
    "column": ColumnChartConfig,
    "area": AreaChartConfig,
    "pie": PieChartConfig,
    "scatter": ScatterChartConfig,
    "dualAxes": DualAxesChartConfig,
    "funnel": FunnelChartConfig,
    "heatmap": HeatmapChartConfig,
    "histogram": HistogramChartConfig,
    "box": BoxChartConfig,
    "radar": RadarChartConfig,
    "map": MapChartConfig,
}

_NON_CONFIG_CHART_KEYS = ("dataTableId", "dataRef", "inlineData")

# Fields filled by the renderer at runtime; never part of an add/edit payload.
_RUNTIME_ONLY_CONFIG_FIELDS = frozenset({"chartType", "data", "label"})
_MAX_EMBEDDED_ENUM_VALUES = 8
_MAX_EMBEDDED_DESCRIPTION_CHARS = 140


def _variant_for_chart_type(chart_type: object) -> tuple[str, type[Any]]:
    value = str(getattr(chart_type, "value", chart_type))
    variant = _CHART_CONFIG_VARIANTS.get(value)
    if variant is None:
        raise ValueError(f"Unknown chartType '{value}'. Expected one of: {FLAT_CHART_TYPE_KEYS}.")
    return value, variant


def _resolve_schema_node(
    node: Mapping[str, Any],
    defs: Mapping[str, Any],
    seen: frozenset[str] = frozenset(),
) -> Mapping[str, Any]:
    ref = node.get("$ref")
    if isinstance(ref, str):
        name = ref.rsplit("/", 1)[-1]
        target = defs.get(name)
        if name in seen or not isinstance(target, Mapping):
            return {}
        return _resolve_schema_node(target, defs, seen | {name})
    any_of = node.get("anyOf")
    if isinstance(any_of, list):
        non_null = [item for item in any_of if item.get("type") != "null"]
        if len(non_null) == 1 and isinstance(non_null[0], Mapping):
            return _resolve_schema_node(non_null[0], defs, seen)
    return node


def _field_spec(node: Mapping[str, Any], defs: Mapping[str, Any]) -> dict[str, Any]:
    """Summarize one JSON-schema property as type/enum/const/default/description."""
    resolved = _resolve_schema_node(node, defs)
    enum_values = resolved.get("enum")
    if isinstance(enum_values, list):
        if len(enum_values) <= _MAX_EMBEDDED_ENUM_VALUES:
            return {"enum": enum_values}
        return {"type": resolved.get("type", "string")}
    if "const" in resolved:
        return {"const": resolved["const"]}
    node_type = resolved.get("type")
    spec: dict[str, Any] = {}
    if node_type == "array":
        items = resolved.get("items")
        item_type = items.get("type") if isinstance(items, Mapping) else None
        spec["type"] = f"array<{item_type}>" if isinstance(item_type, str) else "array"
    elif isinstance(node_type, str):
        spec["type"] = node_type
    else:
        spec["type"] = "object"
    default = resolved.get("default")
    if isinstance(default, (str, int, float, bool)):
        spec["default"] = default
    description = resolved.get("description")
    if (
        isinstance(description, str)
        and description
        and len(description) <= _MAX_EMBEDDED_DESCRIPTION_CHARS
    ):
        spec["description"] = description
    return spec


def _label_with_choices(key: str, spec: Mapping[str, Any]) -> str:
    if "enum" in spec:
        return f"{key} ({'|'.join(str(value) for value in spec['enum'])})"
    if "const" in spec:
        return f"{key} ('{spec['const']}')"
    return key


def describe_chart_config(chart_type: object) -> dict[str, Any]:
    """Return the flat camelCase config contract for one chart type.

    Derived from the generated ``ChartConfig`` variant's JSON schema so the
    model-facing tool cannot drift from the schema hub or runtime validation.
    """
    value, variant = _variant_for_chart_type(chart_type)
    schema = variant.model_json_schema(by_alias=True)
    defs = schema.get("$defs", {})
    properties = schema.get("properties", {})
    required_keys = list(schema.get("required", []))
    required = {key: _field_spec(properties.get(key, {}), defs) for key in required_keys}
    optional = {
        key: _field_spec(prop, defs)
        for key, prop in properties.items()
        if key not in required_keys and key not in _RUNTIME_ONLY_CONFIG_FIELDS
    }

    example: dict[str, Any] = {"chartType": value}
    for key, spec in required.items():
        if "enum" in spec:
            example[key] = spec["enum"][0]
        elif "const" in spec:
            example[key] = spec["const"]
        elif key == "title":
            example[key] = "Chart"
        elif key == "height":
            example[key] = 400
        elif key.endswith("Field"):
            example[key] = "<column>"
        elif spec.get("type") == "number":
            example[key] = 0
        elif spec.get("type") == "boolean":
            example[key] = True
        else:
            example[key] = "<value>"

    return {
        "chartType": value,
        "required": required,
        "optional": optional,
        "example": example,
    }


def chart_config_guide() -> str:
    """Compact per-chartType required-key matrix embedded in the ``add_chart`` description."""
    lines = [
        "`config` is a flat camelCase object: `chartType` plus the keys below (`*` = "
        "required by the chart schema; `add_chart` supplies `title`/`height` defaults). "
        "get_chart_config_schema(chart_type) lists optional fields, enum choices, and an "
        "example."
    ]
    for value, variant in _CHART_CONFIG_VARIANTS.items():
        schema = variant.model_json_schema(by_alias=True)
        defs = schema.get("$defs", {})
        properties = schema.get("properties", {})
        required_text = ", ".join(
            f"{_label_with_choices(key, _field_spec(properties.get(key, {}), defs))}*"
            for key in schema.get("required", [])
        )
        lines.append(f"- {value}: {required_text}")
    lines.append(
        "Common optional: colorField (series split), aggregate (sum|avg|count|max|min|none), "
        "colorPalette, numberFormat; boxType (box|boxplot), radar coordinateType (radar|polar), "
        "dualAxes left/rightChartType (interval|line|area)."
    )
    return "\n".join(lines)


def parse_flat_chart_config(config: Mapping[str, Any]) -> ChartConfig:
    """Validate a flat camelCase chart config payload into a ``ChartConfig``.

    Requires an explicit ``chartType``: every ``ChartConfig`` variant declares
    ``chartType`` with a default, so pydantic resolves the union by trying the
    variants in order - a payload without an explicit ``chartType`` can
    silently validate another variant's shape (e.g. a bar payload with only
    ``xField``/``yField`` validating as a line config). The selected variant is
    validated directly so errors stay concise instead of listing every union
    member.
    """
    chart_type = config.get("chartType")
    if not isinstance(chart_type, str) or not chart_type.strip():
        raise ValueError(
            f"config must include an explicit, non-empty 'chartType' ({FLAT_CHART_TYPE_KEYS})"
        )
    normalized_type = chart_type.strip()
    variant = _CHART_CONFIG_VARIANTS.get(normalized_type)
    if variant is None:
        raise ValueError(
            f"Unknown chartType '{chart_type}'. Expected one of: {FLAT_CHART_TYPE_KEYS}."
        )

    for key in _NON_CONFIG_CHART_KEYS:
        if key in config:
            raise ValueError(
                f"'{key}' is not a chart config field: the data source is set by the tool's "
                "data_table_id argument, and updating a chart cannot change it."
            )

    try:
        validated = variant.model_validate(dict(config))
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error.get('loc', ())) or '<config>'}: "
            f"{error.get('msg', 'invalid')}"
            for error in exc.errors()[:4]
        ).rstrip(".")
        spec = describe_chart_config(normalized_type)
        required_keys = ", ".join(spec["required"])
        example = json.dumps(spec["example"], ensure_ascii=True, separators=(",", ":"))
        raise ValueError(
            f"Invalid {normalized_type} chart config: {details}. "
            f"Required: {required_keys}. Example: {example}"
        ) from exc
    return ChartConfig(validated)


def validate_distinct_pie_fields(angle_field: str, color_field: str) -> None:
    """Value (angle) and category (color) fields must differ for a pie chart."""
    if angle_field == color_field:
        raise ValueError("Value field (angle) and Category field (color) must be different")


def build_chart_data_summary(chart: ChartDocument) -> DataTableSummary | None:
    """Build the chart result's data-table summary from embedded data when present."""
    if not chart.inline_data:
        return None

    table = chart.inline_data.table
    row_count = 0
    if table is not None:
        row_count = table.row_count if table.row_count is not None else len(table.rows or [])
    return DataTableSummary(
        columns=(table.columns or []) if table is not None else [],
        row_count=row_count,
        data_id=chart.data_ref.data_id if chart.data_ref else None,
    )
