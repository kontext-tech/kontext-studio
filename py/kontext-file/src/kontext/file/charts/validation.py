"""
Chart field validation service - shared validation logic for chart creation.

This service provides validation utilities for chart configurations,
ensuring that field references (x_field, y_field, etc.) exist in data tables.
"""

from kontext.schema import (
    ChartConfig,
    DataTable,
    DataTableSummary,
    InlineData,
)

_FIELD_ATTRIBUTES = (
    "x_field",
    "y_field",
    "bin_field",
    "color_field",
    "size_field",
    "angle_field",
    "left_y_field",
    "right_y_field",
    "left_color_field",
    "right_color_field",
    "compare_field",
    "series_field",
    "x_axis_field",
    "y_axis_field",
    "value_field",
    "shape_field",
    "region_id_field",
)


class ChartFieldValidator:
    """Centralized chart field validation service."""

    @staticmethod
    def extract_field_names_from_config(
        config: ChartConfig,
    ) -> dict[str, str | list[str] | None]:
        """Extract all field names from a chart configuration.

        Args:
            config: Chart configuration to extract fields from

        Returns:
            Dictionary mapping field types to field names
            Example: {'x_field': 'date', 'y_field': 'sales', 'color_field': 'region'}
        """
        config_root = config.root
        field_names: dict[str, str | list[str] | None] = {}
        for attribute in _FIELD_ATTRIBUTES:
            value = getattr(config_root, attribute, None)
            if value is not None:
                field_names[attribute] = value
        return field_names

    @staticmethod
    def get_column_names_from_data_table(
        inline_data: InlineData | None = None,
        data_table: DataTable | None = None,
        data_table_summary: DataTableSummary | None = None,
    ) -> list[str]:
        """Extract column names from various data-table formats.

        Args:
            inline_data: Optional inline data with embedded tables
            data_table: Optional single data table
            data_table_summary: Optional data table summary

        Returns:
            List of column names available in the data table
        """
        # Try to get columns from embedded data table
        if inline_data and inline_data.table:
            table = inline_data.table
            if table.columns:
                return [col.name for col in table.columns]

        # Try to get columns from single data table
        if data_table and data_table.columns:
            return [col.name for col in data_table.columns]

        # Try to get columns from data table summary
        if data_table_summary and data_table_summary.columns:
            return [col.name for col in data_table_summary.columns]

        return []

    @staticmethod
    def validate_fields(
        field_names: dict[str, str | list[str] | None],
        available_columns: list[str],
        context_name: str,
    ) -> None:
        """Validate that all specified field names exist in available columns.

        Args:
            field_names: Dictionary of field_type -> field_name
                        Example: {'x_field': 'date', 'y_field': 'sales'}
            available_columns: List of available column names from the data table
            context_name: Name of chart/context being validated (for error messages)

        Raises:
            ValueError: If any field does not exist in available columns with
                       detailed error message listing missing fields and
                       available columns
        """
        if not available_columns:
            # Allow validation to pass if no columns available
            # (could be lazy-loaded data)
            return

        missing_fields = []
        for field_type, field_name in field_names.items():
            if isinstance(field_name, list):
                for index, item in enumerate(field_name):
                    if not item or item not in available_columns:
                        missing_fields.append(f"{field_type}[{index}]='{item}'")
                continue

            if not field_name or field_name not in available_columns:
                missing_fields.append(f"{field_type}='{field_name}'")

        if missing_fields:
            error_msg = (
                f"Invalid chart configuration for '{context_name}': "
                f"fields {', '.join(missing_fields)} do not exist in the data table. "
                f"Available columns: {', '.join(available_columns)}"
            )
            raise ValueError(error_msg)

    @staticmethod
    def validate_config_against_data_table(
        config: ChartConfig,
        inline_data: InlineData | None = None,
        data_table: DataTable | None = None,
        data_table_summary: DataTableSummary | None = None,
        context_name: str = "chart",
    ) -> None:
        """Validate a chart config against a data table in one call.

        Convenience method that combines field extraction, column extraction,
        and validation.

        Args:
            config: Chart configuration to validate
            inline_data: Optional inline data with embedded tables
            data_table: Optional single data table
            data_table_summary: Optional data table summary
            context_name: Name of chart/context being validated (for error messages)

        Raises:
            ValueError: If validation fails with detailed error message
        """
        field_names = ChartFieldValidator.extract_field_names_from_config(config)
        available_columns = ChartFieldValidator.get_column_names_from_data_table(
            inline_data=inline_data,
            data_table=data_table,
            data_table_summary=data_table_summary,
        )
        ChartFieldValidator.validate_fields(field_names, available_columns, context_name)
