"""
Base class for schema profilers using DuckDB with local storage support.

Uses DuckDB for in-memory schema analysis of local files.
"""

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

import duckdb

from kontext.common.query.duckdb_config import (
    configure_duckdb_engine,
    get_duckdb_config,
)
from kontext.common.utils.datetime_utils import utc_now
from kontext.common.utils.sql_utils import parse_describe_nullability, quote_identifier
from kontext.schema import (
    ColumnModel,
    ColumnStatsModel,
    FileMetadataModel,
    FileSchemaModel,
    FileStatsModel,
    TableSchemaModel,
    TableStatsModel,
)

from .models import ProfilerParameters, SchemaProfilingError
from .type_mapping import (
    is_numeric_type,
    is_text_type,
    map_duckdb_type_to_column_data_type,
)

if TYPE_CHECKING:
    from .models import SchemaProfilingResult


class SchemaProfilerBase(ABC):
    """Base abstract class for schema profiling files via DuckDB.

    Supports local filesystem paths.
    """

    # Threshold for distinct values to consider a column as categorical
    # (low cardinality) for which we collect top values. Typically used for
    # indexing sample values in vector databases.
    CATEGORICAL_THRESHOLD = 50

    # Max number of top values to collect for categorical columns
    TOP_VALUES_LIMIT = 10

    # Max number of raw sample values to collect for any column
    SAMPLES_LIMIT = 5

    logger: logging.Logger
    PROFILING_METHOD: str
    STATS_SOURCE_PRIMARY: str = "duckdb_desc"
    _temp_view_name: str

    def __init__(self, params: ProfilerParameters):
        self.uri = params.uri
        self.file_type = params.file_type
        self.file_name = params.file_name or params.uri.split("/")[-1]
        self.file_size_bytes = params.file_size_bytes
        self.project_id = params.project_id
        self._connection: duckdb.DuckDBPyConnection | None = None

    def __enter__(self):
        self._initialize_duckdb()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._connection:
            self._connection.close()
            self._connection = None

    def _initialize_duckdb(self) -> None:
        """Initialize DuckDB for local file access."""
        try:
            self._connection = duckdb.connect(":memory:", config=get_duckdb_config())
            configure_duckdb_engine(self._connection)
        except Exception as e:
            raise SchemaProfilingError(
                f"Failed to initialize DuckDB: {e!s}",
                file_path=self.uri,
                original_error=e,
            ) from e

    def _get_column_statistics(self, col_name: str, col_type: str) -> "ColumnStatsModel":
        """Per-column statistics; implemented by profilers that produce stats."""
        raise NotImplementedError

    def _column_stats_via_sql(
        self,
        col_name: str,
        col_type: str,
        *,
        cast_numeric: bool = True,
        exclude_empty_numeric: bool = False,
        include_samples: bool = False,
    ) -> ColumnStatsModel:
        """Collect column statistics from the profiler's temporary DuckDB view."""
        try:
            assert self._connection is not None
            col_id = quote_identifier(col_name)

            result = self._connection.execute(
                f"""
                SELECT
                    COUNT(DISTINCT {col_id}) as distinct_count,
                    COUNT(*) - COUNT({col_id}) as null_count,
                    COUNT(*) as total_count
                FROM {self._temp_view_name}
                """
            ).fetchone()
            if not result:
                return ColumnStatsModel(column_name=col_name, stats_source="no_data")

            distinct_count, null_count, total_count = result
            completeness_score = (
                (total_count - null_count) / total_count if total_count > 0 else 0.0
            )

            min_value = None
            max_value = None
            avg_value = None
            std_dev = None
            max_length = None
            top_values = None
            samples = None

            if is_numeric_type(col_type):
                try:
                    numeric_columns = f"CAST({col_id} AS DOUBLE)" if cast_numeric else col_id
                    where_clause = f"{col_id} IS NOT NULL"
                    if exclude_empty_numeric:
                        where_clause += f" AND {col_id} != ''"
                    numeric_result = self._connection.execute(
                        f"""
                        SELECT
                            MIN({numeric_columns}) as min_val,
                            MAX({numeric_columns}) as max_val,
                            AVG({numeric_columns}) as avg_val,
                            STDDEV({numeric_columns}) as std_dev
                        FROM {self._temp_view_name}
                        WHERE {where_clause}
                        """
                    ).fetchone()
                    if numeric_result:
                        min_value = numeric_result[0]
                        max_value = numeric_result[1]
                        avg_value = numeric_result[2]
                        std_dev = numeric_result[3]
                except Exception as e:
                    self.logger.warning(f"Failed to get numeric stats for {col_name}: {e}")

            elif is_text_type(col_type):
                try:
                    text_result = self._connection.execute(
                        f"""
                        SELECT MAX(LENGTH({col_id})) as max_length
                        FROM {self._temp_view_name}
                        WHERE {col_id} IS NOT NULL
                        """
                    ).fetchone()
                    if text_result:
                        max_length = text_result[0]
                except Exception as e:
                    self.logger.warning(f"Failed to get text stats for {col_name}: {e}")

            if distinct_count <= self.CATEGORICAL_THRESHOLD:
                try:
                    top_values_result = self._connection.execute(
                        f"""
                        SELECT {col_id}, COUNT(*) as freq
                        FROM {self._temp_view_name}
                        WHERE {col_id} IS NOT NULL
                        GROUP BY {col_id}
                        ORDER BY freq DESC
                        LIMIT {self.TOP_VALUES_LIMIT}
                        """
                    ).fetchall()
                    if top_values_result:
                        top_values = {str(row[0]): row[1] for row in top_values_result}
                except Exception as e:
                    self.logger.warning(f"Failed to get top values for {col_name}: {e}")

            if include_samples:
                try:
                    samples_result = self._connection.execute(
                        f"""
                        SELECT {col_id}
                        FROM {self._temp_view_name}
                        WHERE {col_id} IS NOT NULL
                        LIMIT {self.SAMPLES_LIMIT}
                        """
                    ).fetchall()
                    if samples_result:
                        samples = [row[0] for row in samples_result]
                except Exception as e:
                    self.logger.warning(f"Failed to get samples for {col_name}: {e}")

            return ColumnStatsModel(
                column_name=col_name,
                distinct_count=distinct_count,
                null_count=null_count,
                completeness_score=completeness_score,
                min_value=min_value,
                max_value=max_value,
                std_dev=std_dev,
                median_value=None,
                avg_value=avg_value,
                max_length=max_length,
                top_values=top_values,
                samples=samples,
                true_count=None,
                false_count=None,
                true_ratio=None,
                stats_source=self.STATS_SOURCE_PRIMARY,
            )

        except Exception as e:
            self.logger.warning(f"Failed to get statistics for column {col_name}: {e!s}")
            return ColumnStatsModel(column_name=col_name)

    def _build_columns(self, schema_info: list[tuple]) -> list[ColumnModel]:
        columns: list[ColumnModel] = []
        for col_name, col_type, col_nullable in schema_info:
            columns.append(
                ColumnModel(
                    name=col_name,
                    data_type=map_duckdb_type_to_column_data_type(col_type),
                    nullable=parse_describe_nullability(col_nullable),
                    description=None,
                    max_length=None,
                    precision=None,
                    scale=None,
                    physical_type=None,
                    logical_type=None,
                    encoding=None,
                    column_order=len(columns),
                )
            )
        return columns

    def _build_file_schema(
        self,
        schema_info: list[tuple],
        *,
        encoding: str | None,
        compression_type: str | None = None,
        delimiter: str | None = None,
        has_header: bool | None = None,
        format_specific_metadata: dict[str, Any],
    ) -> FileSchemaModel:
        return FileSchemaModel(
            version="1.0",
            metadata=FileMetadataModel(
                file_name=self.file_name,
                file_type=self.file_type,
                encoding=encoding,
                compression_type=compression_type,
                delimiter=delimiter,
                has_header=has_header,
                format_specific_metadata=format_specific_metadata,
            ),
            sub_schemas=[
                TableSchemaModel(
                    table_name=self.file_name,
                    columns=self._build_columns(schema_info),
                    is_partitioned=False,
                    partition_columns=None,
                )
            ],
            last_modified=None,
            serde_info=None,
        )

    def _create_file_stats(self, schema_info: list[tuple], row_count: int) -> FileStatsModel:
        column_stats = [
            self._get_column_statistics(col_name, col_type)
            for col_name, col_type, _col_nullable in schema_info
        ]
        total_nulls = sum(stats.null_count or 0 for stats in column_stats)
        total_cells = row_count * len(column_stats) if row_count and column_stats else 0
        null_percentage = total_nulls / total_cells if total_cells > 0 else 0.0
        return FileStatsModel(
            profiling_date=utc_now(),
            profiling_method=self.PROFILING_METHOD,
            sub_schemas=[
                TableStatsModel(
                    table_name=self.file_name,
                    estimated_row_count=row_count,
                    null_percentage=null_percentage,
                    column_stats=column_stats,
                )
            ],
        )

    def _extract_schema_info(self) -> list[tuple[str, str, str]]:
        """Extract schema information using DuckDB's DESCRIBE command."""
        try:
            assert self._connection is not None
            result = self._connection.execute(f"DESCRIBE {self._temp_view_name}").fetchall()
            schema_info = [(row[0], row[1], row[2]) for row in result]
            self.logger.debug(f"Extracted schema info for {len(schema_info)} columns")
            return schema_info
        except Exception as e:
            error_msg = f"Failed to extract schema information: {e!s}"
            self.logger.error(error_msg)
            raise SchemaProfilingError(error_msg) from e

    def _get_row_count(self) -> int:
        """Get the total number of rows in the temporary view."""
        try:
            assert self._connection is not None
            result = self._connection.execute(
                f"SELECT COUNT(*) FROM {self._temp_view_name}"
            ).fetchone()
            if result is None:
                return 0
            if isinstance(result, tuple | list):
                return int(result[0]) if result else 0
            return int(result)
        except Exception as e:
            self.logger.warning(f"Failed to get row count: {e!s}")
            return 0

    def _cleanup_temp_resources(self) -> None:
        """Drop the temporary view if it exists."""
        try:
            if self._connection:
                self._connection.execute(f"DROP VIEW IF EXISTS {self._temp_view_name}")
                self.logger.debug("Cleaned up temporary view")
        except Exception as e:
            self.logger.warning(f"Failed to cleanup temporary resources: {e!s}")

    @property
    def storage_path(self) -> str:
        """Get the full storage path for the file."""
        return self.uri

    @abstractmethod
    def profile(self) -> "SchemaProfilingResult":
        pass
