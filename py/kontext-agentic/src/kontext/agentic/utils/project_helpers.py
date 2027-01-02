"""Helper utilities for working with project models and summaries."""

from collections.abc import Sequence

from kontext.common.catalog.catalog_aliases import DataSourceScope, format_data_source_line
from kontext.schema import ProjectModel, ProjectNavModel


def generate_project_summary(project: ProjectModel, exclude_none: bool = True) -> str:
    """Generate a compact project summary from a ProjectModel.

    Creates a ProjectNavModel from the full ProjectModel and returns
    its JSON representation with camelCase field names.

    Args:
        project: The full project model
        exclude_none: Whether to exclude fields with None values

    Returns:
        JSON string with fields: id, projectName, projectCode, accessLevel
    """
    nav = ProjectNavModel(
        id=project.id,
        project_name=project.project_name,
        project_code=project.project_code,
        access_level=project.access_level,
    )
    # Use alias (camelCase) for API-compatible output
    try:
        return nav.model_dump_json(by_alias=True, exclude_none=exclude_none)
    except Exception:
        return nav.model_dump_json(by_alias=True, indent=None, exclude_none=exclude_none)


def generate_data_sources_summary(
    project: ProjectModel,
    *,
    data_sources: Sequence[DataSourceScope] | None = None,
    working_tables_summary: str | None = None,
) -> str:
    """Generate project context plus available data sources and working tables."""
    sections = [generate_project_summary(project)]
    if data_sources:
        lines = ["**Available Data Sources** (reference tables as `catalog.schema.table`):"]
        lines.extend(format_data_source_line(scope) for scope in data_sources)
        lines.append(
            "Federated sources and the lakehouse share one DuckDB session, so they can be "
            "joined directly with DuckDB SQL. Native pushdown sources use their own dialect "
            'and must be queried by passing `connection="<alias>"` to the SQL tools.'
        )
        sections.append("\n".join(lines))
    if working_tables_summary:
        sections.append(
            "**Working Tables** (current chat results, queryable from `execute_sql`):\n"
            f"{working_tables_summary}"
        )
    return "\n\n".join(sections)
