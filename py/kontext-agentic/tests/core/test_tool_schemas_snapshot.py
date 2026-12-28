"""Snapshot regression for the model-facing tool schema renderer."""

from __future__ import annotations

from typing import Any

from kontext.agentic.core.context import RuntimeToolContext
from kontext.agentic.core.tool_schemas import render_tool_schema
from kontext.agentic.tools.sql_tool import SqlTools


def test_sql_execute_tool_schema_snapshot() -> None:
    schema = render_tool_schema(SqlTools.execute_sql)
    parameters = schema["parameters"]

    assert schema["name"] == "execute_sql"
    assert parameters["required"] == ["sql"]
    assert list(parameters["properties"]) == ["sql", "title", "store_result_threshold_rows"]
    assert parameters["properties"]["sql"] == {
        "type": "string",
        "description": "SQL query string.",
    }
    assert parameters["properties"]["title"] == {
        "anyOf": [{"type": "string"}, {"type": "null"}],
        "description": "Result title.",
    }
    assert parameters["properties"]["store_result_threshold_rows"] == {
        "anyOf": [{"type": "integer"}, {"type": "null"}],
        "description": "Auto-persist result if rows exceed this limit.",
    }


def test_schema_excludes_only_container_and_runtime_context_params() -> None:
    def sample_tool(
        agent: str,
        query: str = "",
        run_context: RuntimeToolContext | None = None,
    ) -> str:
        """Search with optional runtime context.

        :param agent: Agent label.
        :param query: Search query.
        """
        return query

    schema = render_tool_schema(sample_tool)
    properties = schema["parameters"]["properties"]

    assert list(properties) == ["agent", "query"]
    assert schema["parameters"]["required"] == ["agent"]
    assert "run_context" not in properties
    assert properties["agent"] == {"type": "string", "description": "Agent label."}
    assert properties["query"] == {"type": "string", "description": "Search query."}


def test_freeform_and_mapping_parameter_schemas() -> None:
    def sample_tool(
        data: Any,
        payload: object,
        counts: dict[str, int],
        labels: dict[str, Any],
    ) -> str:
        """Accept freeform values and mappings."""
        return ""

    schema = render_tool_schema(sample_tool)
    properties = schema["parameters"]["properties"]

    assert properties["data"] == {}
    assert properties["payload"] == {}
    assert properties["counts"] == {
        "type": "object",
        "additionalProperties": {"type": "integer"},
    }
    assert properties["labels"] == {
        "type": "object",
        "additionalProperties": {},
    }
    assert "propertyNames" not in properties["counts"]
