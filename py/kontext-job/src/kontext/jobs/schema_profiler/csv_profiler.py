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


class CsvSchemaProfiler(SchemaProfilerBase):
    """Schema profiler for CSV and delimited text files using DuckDB's
    built-in capabilities"""

    # Constants for consistency
    STATS_SOURCE_PRIMARY = "duckdb_desc"
    STATS_SOURCE_FALLBACK = "duckdb_desc"
    PROFILING_METHOD = "duckdb_csv"
    DEFAULT_ENCODING = "utf-8"

    def __init__(self, params: ProfilerParameters):
        super().__init__(params)
        self.logger = logging.getLogger(__name__)
        self._temp_view_name = generate_temp_view_name("temp_csv_view")

    def profile(self) -> SchemaProfilingResult:
        """Profile CSV file using DuckDB's built-in features for robust schema and
        statistics extraction"""
        try:
            self.logger.info(f"Starting CSV schema profiling for {self.storage_path}")

            if not self._connection:
                raise SchemaProfilingError("DuckDB connection not initialized")

            # Get CSV-specific parameters
            delimiter = self._get_delimiter()
            csv_options = self._get_csv_options()

            self.logger.debug(f"Using delimiter: '{delimiter}', options: {csv_options}")

            # Create temporary view for CSV file
            self._create_csv_view(delimiter, csv_options)

            # Extract schema using DuckDB's DESCRIBE
            schema_info = self._extract_schema_info()

            # Get row count and basic file info
            row_count = self._get_row_count()

            # Build file schema using generated API models
            file_schema = self._build_file_schema(
                schema_info,
                encoding=self.DEFAULT_ENCODING,
                delimiter=delimiter,
                has_header=csv_options.get("header", True),
                format_specific_metadata=csv_options,
            )

            # Build file stats using generated API models
            file_stats = self._create_file_stats(schema_info, row_count)

            self.logger.info(
                f"Successfully profiled CSV file: {len(schema_info)} columns, {row_count} rows"
            )
            return SchemaProfilingResult.success_result(file_schema, file_stats)

        except Exception as e:
            error_msg = f"Failed to profile CSV file {self.storage_path}: {e!s}"
            self.logger.error(error_msg, exc_info=True)
            return SchemaProfilingResult.failure_result(error_msg, [error_msg])

        finally:
            self._cleanup_temp_resources()

    def _get_column_statistics(self, col_name: str, col_type: str) -> ColumnStatsModel:
        """Get column statistics as ColumnStatsModel object"""
        if not self._connection:
            return ColumnStatsModel(column_name=col_name)
        return self._column_stats_via_sql(
            col_name,
            col_type,
            exclude_empty_numeric=True,
            include_samples=True,
        )

    def _get_delimiter(self) -> str:
        """Get the appropriate delimiter for the CSV file based on file type"""
        delimiter_map = {
            FileFormatType.CSV: ",",
            FileFormatType.TSV: "\t",
        }
        return delimiter_map.get(self.file_type, ",")

    def _get_csv_options(self) -> dict[str, Any]:
        """Get optimized CSV reading options for DuckDB read_csv function"""
        return {
            "header": True,  # Assume first row contains column headers
            "auto_detect": True,  # Enable automatic type and delimiter detection
            "sample_size": 50000,  # Large sample for accurate type detection
            "max_line_size": 1048576,  # 1MB max line size for robust parsing
            "ignore_errors": False,  # Fail fast on malformed data
            "null_padding": True,  # Handle missing values gracefully
            "all_varchar": False,  # Enable type detection (not all text)
            "normalize_names": False,  # Keep original column names
            "union_by_name": True,  # Union files by column name for consistency
        }

    def _create_csv_view(self, delimiter: str, csv_options: dict[str, Any]) -> None:
        """Create a temporary view of the CSV file for querying"""
        try:
            if not self._connection:
                raise SchemaProfilingError("DuckDB connection not initialized")

            assert self._connection is not None

            # Build the read_csv function call with options
            storage_path_lit = escape_sql_literal(self.storage_path)
            delimiter_lit = escape_sql_literal(delimiter)

            options_list = []
            for k, v in csv_options.items():
                if isinstance(v, str):
                    options_list.append(f"{k}={escape_sql_literal(v)}")
                elif isinstance(v, bool):
                    options_list.append(f"{k}={str(v).lower()}")
                else:
                    options_list.append(f"{k}={v}")

            options_str = ", ".join(options_list)

            create_view_sql = f"""
                CREATE OR REPLACE TEMP VIEW {self._temp_view_name} AS
                SELECT * FROM read_csv(
                    {storage_path_lit},
                    delim={delimiter_lit},
                    {options_str}
                )
            """

            self.logger.debug(f"Creating CSV view with SQL: {create_view_sql}")
            self._connection.execute(create_view_sql)

            # Verify the view was created successfully
            test_query = f"SELECT COUNT(*) FROM {self._temp_view_name}"
            result = self._connection.execute(test_query).fetchone()
            if result:
                self.logger.debug(f"CSV view created successfully with {result[0]} rows")

        except Exception as e:
            error_msg = f"Failed to create CSV view: {e!s}"
            self.logger.error(error_msg)
            raise SchemaProfilingError(error_msg) from e
