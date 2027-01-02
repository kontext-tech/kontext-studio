"""File-type inference helpers for the file domain."""

from __future__ import annotations

from kontext.common.constants import DataLakeConstants
from kontext.schema import FileFormatType

EXTENSION_TO_FILE_TYPE: dict[str, FileFormatType] = {
    "csv": FileFormatType.CSV,
    "tsv": FileFormatType.TSV,
    "parquet": FileFormatType.PARQUET,
    "json": FileFormatType.JSON,
    "jsonl": FileFormatType.JSONL,
    "md": FileFormatType.MARKDOWN,
    "markdown": FileFormatType.MARKDOWN,
    "pdf": FileFormatType.PDF,
    "png": FileFormatType.IMAGE,
    "jpg": FileFormatType.IMAGE,
    "jpeg": FileFormatType.IMAGE,
    "gif": FileFormatType.IMAGE,
    "webp": FileFormatType.IMAGE,
    "svg": FileFormatType.IMAGE,
    "txt": FileFormatType.TEXT,
    "sql": FileFormatType.TEXT,
    "yaml": FileFormatType.TEXT,
    "yml": FileFormatType.TEXT,
    "kontext": FileFormatType.NOTEBOOK,
    "drawio": FileFormatType.DRAWIO,
    "dt": FileFormatType.DATATABLE,
    "chart": FileFormatType.CHART,
    "xlsx": FileFormatType.EXCEL,
    "xls": FileFormatType.EXCEL,
}


def infer_file_type(filename: str, content_type: str) -> FileFormatType:
    """Infer file format from filename extension and content type."""
    if filename:
        ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
        if ext in EXTENSION_TO_FILE_TYPE:
            return EXTENSION_TO_FILE_TYPE[ext]

    content_type_lower = content_type.lower()

    if "csv" in content_type_lower:
        return FileFormatType.CSV
    if "json" in content_type_lower:
        if "jsonl" in content_type_lower or "lines" in content_type_lower:
            return FileFormatType.JSONL
        return FileFormatType.JSON
    if "parquet" in content_type_lower:
        return FileFormatType.PARQUET
    if "tab-separated" in content_type_lower or "tsv" in content_type_lower:
        return FileFormatType.TSV
    if "markdown" in content_type_lower:
        return FileFormatType.MARKDOWN
    if "pdf" in content_type_lower:
        return FileFormatType.PDF
    if content_type_lower.startswith("image/"):
        return FileFormatType.IMAGE
    if content_type_lower.startswith("text/"):
        return FileFormatType.TEXT
    if "excel" in content_type_lower or "spreadsheet" in content_type_lower:
        return FileFormatType.EXCEL

    return FileFormatType.DEFAULT


def should_trigger_profiling_job(file_type: FileFormatType) -> bool:
    """Check if this file type should trigger a schema profiling job."""
    return DataLakeConstants.is_supported_data_file_type(file_type)
