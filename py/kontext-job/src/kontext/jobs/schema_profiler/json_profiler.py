import logging
from typing import Any

from kontext.common.utils.sql_utils import (
    escape_sql_literal,
    generate_temp_view_name,
)
from kontext.schema import (
    ColumnStatsModel,
    FileFormatType,
)

from .models import ProfilerParameters, SchemaProfilingError, SchemaProfilingResult
from .profiler_base import SchemaProfilerBase


class JsonSchemaProfiler(SchemaProfilerBase):
    """Schema profiler for JSON and JSONL files using DuckDB's built-in capabilities"""

    # Constants for consistency
    STATS_SOURCE_PRIMARY = "duckdb_desc"
    PROFILING_METHOD = "duckdb_json"
    DEFAULT_ENCODING = "utf-8"

    def __init__(self, params: ProfilerParameters):
        super().__init__(params)
        self.logger = logging.getLogger(__name__)
        self._temp_view_name = generate_temp_view_name("temp_json_view")

    def profile(self) -> SchemaProfilingResult:
        """Profile JSON/JSONL file using DuckDB's built-in features"""
        try:
            self.logger.info(f"Starting JSON schema profiling for {self.storage_path}")

            if not self._connection:
                raise SchemaProfilingError("DuckDB connection not initialized")

            # Type assertion for better static analysis
            assert self._connection is not None

            # Get JSON-specific parameters
            json_options = self._get_json_options()

            # Create temporary view for JSON file
            self._create_json_view(json_options)

            # Extract schema using DuckDB's DESCRIBE
            schema_info = self._extract_schema_info()

            # Get row count
            row_count = self._get_row_count()

            # Build file schema and stats using generated API models
            file_schema = self._build_file_schema(
                schema_info,
                encoding=self.DEFAULT_ENCODING,
                format_specific_metadata=json_options,
            )
            file_stats = self._create_file_stats(schema_info, row_count)

            self.logger.info(
                f"Successfully profiled JSON file: {len(schema_info)} columns, {row_count} rows"
            )
            return SchemaProfilingResult.success_result(file_schema, file_stats)

        except Exception as e:
            error_msg = f"Failed to profile JSON file {self.storage_path}: {e!s}"
            self.logger.error(error_msg, exc_info=True)
            return SchemaProfilingResult.failure_result(error_msg, [error_msg])

        finally:
            self._cleanup_temp_resources()

    def _get_column_statistics(self, col_name: str, col_type: str) -> ColumnStatsModel:
        """Get basic column statistics as ColumnStats object"""
        if not self._connection:
            return ColumnStatsModel(column_name=col_name)
        return self._column_stats_via_sql(col_name, col_type)

    def _get_json_options(self) -> dict[str, Any]:
        """Get JSON reading options for DuckDB"""
        # Different options for JSON vs JSONL
        if self.file_type == FileFormatType.JSONL:
            return {
                "format": "newline_delimited",
                "auto_detect": True,
                "sample_size": 50000,
                "maximum_depth": 10,
            }
        else:
            return {
                "format": "auto",
                "auto_detect": True,
                "sample_size": 50000,
                "maximum_depth": 10,
            }

    def _create_json_view(self, json_options: dict[str, Any]) -> None:
        """Create a temporary view of the JSON file for querying"""
        try:
            if not self._connection:
                raise SchemaProfilingError("DuckDB connection not initialized")

            assert self._connection is not None

            # Build the read_json function call with options
            storage_path_lit = escape_sql_literal(self.storage_path)
            options_list = []
            for k, v in json_options.items():
                if isinstance(v, str):
                    options_list.append(f"{k}={escape_sql_literal(v)}")
                elif isinstance(v, bool):
                    options_list.append(f"{k}={str(v).lower()}")
                else:
                    options_list.append(f"{k}={v}")

            options_str = ", ".join(options_list)

            create_view_sql = f"""
                CREATE OR REPLACE TEMP VIEW {self._temp_view_name} AS
                SELECT * FROM read_json(
                    {storage_path_lit},
                    {options_str}
                )
            """

            self.logger.debug(f"Creating JSON view with SQL: {create_view_sql}")
            self._connection.execute(create_view_sql)

        except Exception as e:
            error_msg = f"Failed to create JSON view: {e!s}"
            self.logger.error(error_msg)
            raise SchemaProfilingError(error_msg) from e
