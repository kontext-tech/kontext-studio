"""
Base class for schema profilers using DuckDB with local storage support.

Uses DuckDB for in-memory schema analysis of local files.
"""

import logging
import os
import tempfile
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

import duckdb

from kontext.common.constants import QueryConstants
from kontext.common.utils.datetime_utils import utc_now
from kontext.common.utils.sql_utils import parse_describe_nullability
from kontext.schema import (
    ColumnModel,
    FileMetadataModel,
    FileSchemaModel,
    FileStatsModel,
    TableSchemaModel,
    TableStatsModel,
)

from .models import ProfilerParameters, SchemaProfilingError
from .type_mapping import map_duckdb_type_to_column_data_type

if TYPE_CHECKING:
    from kontext.schema import ColumnStatsModel

    from .models import SchemaProfilingResult


def _default_temp_directory() -> str:
    """Resolve the directory DuckDB may spill to when memory is exhausted."""
    configured = os.environ.get("KONTEXT_DUCKDB_TEMP_DIR")
    if configured:
        os.makedirs(configured, exist_ok=True)
        return configured
    return tempfile.gettempdir()


def get_duckdb_config() -> dict:
    """Same resource guards as the query engine (see engine/session/duckdb_utils)."""
    config: dict[str, str] = {}
    ext_dir = os.environ.get("KONTEXT_EXTENSIONS_DIR")
    if ext_dir and os.path.exists(ext_dir):
        config["extension_directory"] = ext_dir
    config.setdefault("memory_limit", QueryConstants.DUCKDB_MEMORY_LIMIT)
    config.setdefault("threads", str(QueryConstants.DUCKDB_MAX_THREADS))
    config.setdefault("temp_directory", _default_temp_directory())
    return config


def configure_duckdb_engine(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(f"SET threads={QueryConstants.DUCKDB_MAX_THREADS}")
    connection.execute(f"SET memory_limit='{QueryConstants.DUCKDB_MEMORY_LIMIT}'")
    temp_dir = _default_temp_directory().replace("'", "''")
    connection.execute(f"SET temp_directory='{temp_dir}'")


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
