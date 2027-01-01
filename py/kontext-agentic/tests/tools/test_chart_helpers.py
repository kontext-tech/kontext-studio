"""Tests for flat chart config parsing."""

from __future__ import annotations

import pytest

from kontext.agentic.tools.chart_helpers import parse_flat_chart_config


def test_parse_flat_chart_config_validates_selected_variant():
    config = parse_flat_chart_config(
        {
            "chartType": "map",
            "title": "Customers by state",
            "height": 400,
            "sourceCode": "au",
            "levelCode": "ste",
            "regionIdField": "state_code",
            "valueField": "customer_count",
        }
    )

    assert config.root.chart_type == "map"


def test_parse_flat_chart_config_rejects_non_config_keys_concisely():
    with pytest.raises(ValueError, match="dataTableId"):
        parse_flat_chart_config(
            {
                "chartType": "map",
                "title": "Customers by state",
                "height": 400,
                "sourceCode": "au",
                "levelCode": "ste",
                "regionIdField": "state_code",
                "valueField": "customer_count",
                "dataTableId": "abc",
            }
        )


def test_parse_flat_chart_config_reports_single_variant_errors():
    with pytest.raises(ValueError) as exc_info:
        parse_flat_chart_config(
            {
                "chartType": "map",
                "title": "Customers by state",
                "sourceCode": "au",
                "levelCode": "ste",
                "regionIdField": "state_code",
                "valueField": "customer_count",
            }
        )

    message = str(exc_info.value)
    assert message.startswith("Invalid map chart config:")
    assert "height" in message
    assert "LineChartConfig" not in message


def test_parse_flat_chart_config_rejects_unknown_chart_type():
    with pytest.raises(ValueError, match="Unknown chartType 'donut'"):
        parse_flat_chart_config({"chartType": "donut"})


def test_parse_flat_chart_config_error_includes_required_keys_and_example():
    with pytest.raises(ValueError) as exc_info:
        parse_flat_chart_config(
            {
                "chartType": "pie",
                "title": "Share by stage",
                "height": 400,
                "colorField": "stage",
            }
        )

    message = str(exc_info.value)
    assert message.startswith("Invalid pie chart config: angleField")
    assert "Required: title, height, angleField." in message
    assert (
        'Example: {"chartType":"pie","title":"Chart","height":400,"angleField":"<column>"}'
        in message
    )
