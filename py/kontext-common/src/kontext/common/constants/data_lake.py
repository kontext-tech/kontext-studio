"""
Data lake constants for Kontext.

File format support is derived from the shared ``FileFormatType`` enum
(``ts/schema/src/core/domains/base/types.ts``).
"""

from kontext.schema import FileFormatType


class DataLakeConstants:
    """Constants related to data lake operations and profiling."""

    # File format types that support data profiling and should be
    # included in raw lakehouse namespaces.
    SUPPORTED_DATA_FILE_TYPES = [
        FileFormatType.CSV,
        FileFormatType.TSV,
        FileFormatType.PARQUET,
        FileFormatType.JSON,
        FileFormatType.JSONL,
        FileFormatType.EXCEL,
    ]

    @staticmethod
    def is_supported_data_file_type(file_type: FileFormatType) -> bool:
        """Check if a file format type is supported for data profiling."""
        return file_type in DataLakeConstants.SUPPORTED_DATA_FILE_TYPES

    @staticmethod
    def get_supported_data_file_types() -> list[FileFormatType]:
        """Get a list of all supported data file format types."""
        return DataLakeConstants.SUPPORTED_DATA_FILE_TYPES.copy()
