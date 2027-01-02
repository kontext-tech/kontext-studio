"""Model conversion helpers for project files."""

from __future__ import annotations

import logging

from kontext.common.utils.datetime_utils import normalize_datetime_utc, utc_now
from kontext.common.utils.file_storage import (
    build_project_file_path,
    normalize_project_file_prefix,
)
from kontext.data.models import ProjectFile
from kontext.schema import (
    ArtifactProvenance,
    FileFormatType,
    FileModel,
    FileSchemaModel,
    FileStatsModel,
    SimpleFileEventData,
)

logger = logging.getLogger(__name__)


def file_to_model(file: ProjectFile) -> FileModel:
    """Convert a ProjectFile entity to a FileModel."""
    if not file.project_id:
        raise ValueError(f"File {file.id} has no project_id")

    try:
        file_type = FileFormatType(file.file_type)
    except ValueError as exc:
        raise ValueError(f"File {file.id} has unknown file_type: {file.file_type}") from exc

    if not file.date_created:
        raise ValueError(f"File {file.id} has no date_created")

    schema_definition = None
    if file.schema_definition:
        schema_definition = FileSchemaModel.model_validate_json(file.schema_definition)

    statistics_data = None
    if file.statistics_data:
        try:
            statistics_data = FileStatsModel.model_validate_json(file.statistics_data)
        except Exception as exc:
            logger.warning(
                "Failed to parse statistics for file %s: %s. "
                "This likely means the Alembic migration hasn't run yet. "
                "Statistics will be skipped for now.",
                file.id,
                exc,
            )
            statistics_data = None

    provenance = None
    if file.provenance:
        try:
            provenance = ArtifactProvenance.model_validate_json(file.provenance)
        except Exception as exc:
            logger.warning(
                "Failed to parse provenance for file %s: %s. The record "
                "predates provenance stamping or the migration hasn't run; "
                "the badge will be omitted.",
                file.id,
                exc,
            )
            provenance = None

    return FileModel(
        id=str(file.id),
        name=file.name,
        prefix=normalize_project_file_prefix(file.prefix),
        path=build_project_file_path(file.name, file.prefix),
        uri=file.uri,
        project_id=str(file.project_id),
        file_type=file_type,
        content_type=file.content_type,
        size=file.size,
        schema_definition=schema_definition,
        statistics_data=statistics_data,
        column_count=file.column_count,
        row_count=file.row_count,
        last_schema_update=normalize_datetime_utc(file.last_schema_update),
        last_stats_update=normalize_datetime_utc(file.last_stats_update),
        owner_id=str(file.owner_id) if file.owner_id else None,
        date_created=normalize_datetime_utc(file.date_created) or utc_now(),
        modified_by_user_id=(str(file.modified_by_user_id) if file.modified_by_user_id else None),
        date_modified=normalize_datetime_utc(file.date_modified),
        is_deleted=file.is_deleted,
        date_deleted=normalize_datetime_utc(file.date_deleted),
        provenance=provenance,
    )


def file_to_simple_data(file: ProjectFile) -> SimpleFileEventData:
    """Convert a ProjectFile entity to SimpleFileEventData for event recording."""
    try:
        file_type = FileFormatType(file.file_type)
    except ValueError:
        file_type = FileFormatType.DEFAULT

    return SimpleFileEventData(id=str(file.id), name=file.name, file_type=file_type)
