"""Shared helpers for flat chart configuration parsing and validation."""

from __future__ import annotations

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
        )
        raise ValueError(f"Invalid {normalized_type} chart config: {details}") from exc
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
