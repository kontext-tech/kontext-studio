"""Chart-block tools for NotebookTools."""

import json
from contextlib import suppress
from typing import Any
from uuid import uuid4

from kontext.agentic.core import RuntimeToolContext
from kontext.agentic.core.tools import (
    ToolAction,
    tool_meta,
    updates_artifact,
)
from kontext.agentic.utils.guid_validation import validate_guids
from kontext.schema import (
    ArtifactType,
    BlockData,
    ChartBlock,
    ChartDocument,
    ChartSpec,
    ChartType,
    DataRef,
    InlineData,
    NotebookBlock,
    NotebookBlockResult,
    NotebookBlockType,
    NotebookMultiBlockResult,
    SqlBlock,
    SqlBlockData,
)

from ..chart_helpers import (
    FLAT_CHART_TYPE_KEYS,
    chart_config_guide,
    describe_chart_config,
    parse_flat_chart_config,
)
from ._core import (
    ChartFieldInputs,
    NotebookCoreMixin,
)

_ADD_CHART_DESCRIPTION = (
    "Add a chart block to a notebook from a flat camelCase chart config. The linked data "
    "table is attached automatically when not yet present in the notebook. "
    "get_chart_config_schema(chart_type) returns the exact enums, optional fields, and an "
    "example for a specific chart type.\n\n" + chart_config_guide()
)


class NotebookChartsMixin(NotebookCoreMixin):
    # Chart Block Tools

    @tool_meta(display_name="Get Chart Config Schema", emit_tool_call=True)
    async def get_chart_config_schema(self, chart_type: ChartType) -> str:
        """Return the exact flat camelCase config fields for one chart type.

        Provides the required keys, allowed enum values, optional fields, and a
        minimal example for the chosen chart type.

        :param chart_type: Chart type to describe.
        """
        try:
            spec = describe_chart_config(chart_type)
        except ValueError as exc:
            return json.dumps({"success": False, "error": str(exc)}, ensure_ascii=True)
        return json.dumps({"success": True, **spec}, ensure_ascii=True)

    @tool_meta(
        NotebookBlockResult,
        action=ToolAction.UPDATE,
        artifact_type=ArtifactType.NOTEBOOK,
        emit_tool_call=True,
        emit_result=True,
        description=_ADD_CHART_DESCRIPTION,
    )
    @validate_guids("notebook_id", "data_table_id")
    async def add_chart(
        self,
        notebook_id: str,
        data_table_id: str,
        config: dict[str, Any],
        title: str = "Chart",
        position: int | None = None,
        run_context: RuntimeToolContext | None = None,
    ) -> str:
        """Add a chart block to a notebook from a flat camelCase chart config.

        Set ``chartType`` (line, bar, column, area, pie, scatter, dualAxes,
        funnel, heatmap, histogram, box, radar, or map), ``title``, ``height``
        and the kind's field keys (e.g. ``xField``/``yField``, ``angleField``,
        ``binField``, ``leftYField``/``rightYField``, or map
        ``sourceCode``/``levelCode``/``regionIdField``/``valueField``).
        ``colorField`` splits series. The data table is attached automatically
        when not yet present in the notebook.

        :param notebook_id: Notebook ID.
        :param data_table_id: Data table ID supplying the chart data.
        :param config: Flat camelCase chart configuration object.
        :param title: Chart title used when ``config`` omits ``title``.
        :param position: Optional block position (omit to append).
        """
        if not isinstance(config, dict) or not config:
            raise ValueError("config must be a non-empty flat chart configuration object")
        config_with_title: dict[str, Any] = {
            "title": title,
            "height": 400.0,
            **config,
        }
        chart_type = str(config_with_title.get("chartType") or "").strip().lower()
        if not chart_type:
            raise ValueError(
                f"config must include an explicit 'chartType' ({FLAT_CHART_TYPE_KEYS})"
            )
        try:
            parsed_config = parse_flat_chart_config(config_with_title)
        except Exception as exc:
            raise ValueError(
                f"Invalid chart config: {exc}. "
                f"get_chart_config_schema('{chart_type}') lists the exact fields."
            ) from exc
        fields: ChartFieldInputs = {
            key: value
            for key, value in config_with_title.items()
            if key.endswith("Field") and isinstance(value, (str, list))
        }
        resolved_title = str(config_with_title.get("title") or title)
        data_table_title = f"Data for {resolved_title}"

        async def create_and_add_chart():
            effective_data_table_id, data_table_attached = await self._ensure_notebook_data_table(
                data_table_id,
                run_context=run_context,
                title=data_table_title,
                position=position,
            )
            chart_position = (
                position + 1 if data_table_attached and position is not None else position
            )

            validation_errors = await self._validate_chart_fields(effective_data_table_id, fields)
            if validation_errors:
                raise ValueError(f"Chart field validation failed: {', '.join(validation_errors)}")

            data_ref, data_source = await self._prepare_chart_data_table(effective_data_table_id)

            return self.editor.add_chart_block(
                chart_config=parsed_config,
                data_ref=data_ref,
                inline_data=data_source,
                position=chart_position,
            )

        block, actions, error = await self._handle_operation(
            f"Adding {chart_type} chart",
            self.project_id,
            notebook_id,
            create_and_add_chart,
            run_context=run_context,
        )

        if error or block is None:
            return self._create_result(
                success=False,
                result_class=NotebookBlockResult,
                notebook_id=notebook_id,
                block_id=None,
                block=None,
                error=error,
                message=f"Error adding {chart_type} chart to notebook {notebook_id}",
            )

        return self._create_result(
            success=True,
            result_class=NotebookBlockResult,
            actions=actions,
            notebook_id=notebook_id,
            block_id=str(block.root.id),
            error=None,
            message=(
                f"Successfully added {chart_type} chart '{resolved_title}'"
                f" to notebook {notebook_id}"
            ),
        )

    @updates_artifact(
        NotebookMultiBlockResult,
        artifact_type=ArtifactType.NOTEBOOK,
        display_name="Import Chart",
        emit_tool_call=True,
    )
    @validate_guids("notebook_id", "chart_id")
    async def import_chart(
        self, notebook_id: str, chart_id: str, position: int | None = None
    ) -> str:
        """Import a chart referenced by chart_id into the notebook.

        This will create two blocks in the notebook:
        1. A data table (SQL) block with the chart's data table
        2. A Chart block with the chart's configuration, linked to the new data table block

        :param notebook_id: The ID of the notebook to import into
        :param chart_id: The ID of the chart document (.chart file) to import
        :param position: Optional position to insert the blocks at
        """

        async def import_chart_op():
            # 1. Fetch the chart document
            if not self.file_service:
                raise ValueError("File service is not available")

            content = await self.file_service.get_file_content(self.project_id, chart_id)
            chart = ChartDocument.model_validate_json(content)

            blocks_added = []

            # 2. Re-construct data table block
            ds_to_use: InlineData | None = chart.inline_data
            effective_ds_id: str

            # Prefer an explicit reference from the chart document if present.
            if chart.data_ref and chart.data_ref.data_id:
                effective_ds_id = chart.data_ref.data_id
            # If the chart only contains embedded data, persist it through the
            # canonical materialization path and use the returned file id.
            elif ds_to_use is not None:
                materialized_id = await self.file_service.materialize_inline_data(
                    project_id=self.project_id,
                    inline_data=ds_to_use,
                    name=(ds_to_use.title or f"Data for {chart.name}"),
                    notebook_id=notebook_id,
                    chat_session_id=self.chat_session_id,
                    sql=chart.data_ref.code if chart.data_ref else None,
                )
                if materialized_id is None:
                    raise ValueError("Chart data table could not be materialized.")
                effective_ds_id = materialized_id
            else:
                effective_ds_id = str(uuid4())

            effective_ds_id = await self.promote_data_table_to_project(effective_ds_id)

            # Check if this data ID is already in the notebook - if so, we do not need to add it again
            existing_sql_block_id = None
            notebook = self.editor.get_notebook()
            for block in notebook.blocks:
                # NotebookBlock wraps the actual block in .root
                b: Any = block.root if hasattr(block, "root") else block
                if (
                    b.type == NotebookBlockType.SQL
                    and hasattr(b.data, "data_ref")
                    and b.data.data_ref
                    and b.data.data_ref.data_id == effective_ds_id
                ):
                    existing_sql_block_id = str(b.id)
                    break

            if not existing_sql_block_id:
                # If we have a reference but no embedded, try to fetch the reference to get SQL
                if not ds_to_use and chart.data_ref and chart.data_ref.data_id:
                    with suppress(Exception):
                        ref_content = await self.file_service.get_file_content(
                            self.project_id, chart.data_ref.data_id
                        )
                        ds_to_use = InlineData.model_validate_json(ref_content)

                # Prepare SQL Block Data
                # Try to get SQL from embedded data table, then from reference, then fallback
                sql_code = None  # InlineData no longer stores SQL
                if not sql_code and chart.data_ref:
                    sql_code = chart.data_ref.code

                if not sql_code:
                    sql_code = f"-- Imported from Chart '{chart.name}'\n-- Original Data Table: {effective_ds_id}"

                sql_block_data = SqlBlockData(
                    code=sql_code,
                    title=f"Data for {chart.name}",
                    data_ref=DataRef(data_id=effective_ds_id),
                    is_executing=False,
                )

                sql_block = SqlBlock(id=str(uuid4()), type="sql", data=sql_block_data)
                nb_sql_block = NotebookBlock(sql_block)

                # Add SQL block
                self.editor.add_block(nb_sql_block, position)
                blocks_added.append(str(sql_block.id))
            else:
                pass

            # 3. Create Chart Block linked to this (new) SQL Block
            chart_config = chart.config
            if not chart_config:
                raise ValueError(f"Chart '{chart.name}' has no configuration.")

            # Add Chart block immediately after the SQL block (if we added one) or at current position
            chart_pos = None
            if position is not None:
                chart_pos = position + 1 if not existing_sql_block_id else position

            # Create a reference that points to the ID used in the SQL block above
            new_ds_ref = DataRef(
                data_id=effective_ds_id,
                connection_id=(chart.data_ref.connection_id if chart.data_ref else None),
                code=chart.data_ref.code if chart.data_ref else None,
            )

            nb_chart_block = self.editor.add_chart_block(
                chart_config=chart_config, data_ref=new_ds_ref, inline_data=None, position=chart_pos
            )

            # Extract ID from the added block
            inner_block: Any = (
                nb_chart_block.root if hasattr(nb_chart_block, "root") else nb_chart_block
            )
            blocks_added.append(str(inner_block.id))

            return blocks_added

        # Execute
        result_block_ids, actions, error = await self._handle_operation(
            f"Importing chart {chart_id}", self.project_id, notebook_id, import_chart_op
        )

        if error:
            return self._create_result(
                success=False,
                result_class=NotebookMultiBlockResult,
                notebook_id=notebook_id,
                block_ids=[],
                error=str(error),
                message=f"Failed to import chart: {error}",
            )

        return self._create_result(
            success=True,
            result_class=NotebookMultiBlockResult,
            actions=actions,
            notebook_id=notebook_id,
            block_ids=result_block_ids or [],
            blocks_count=len(result_block_ids or []),
            message="Successfully imported chart and data table into notebook.",
        )

    @updates_artifact(
        NotebookBlockResult,
        artifact_type=ArtifactType.NOTEBOOK,
        display_name="Edit Chart Block",
        emit_tool_call=True,
    )
    @validate_guids("notebook_id", "block_id")
    async def edit_chart_block(
        self,
        notebook_id: str,
        block_id: str,
        config: dict[str, Any],
        run_context: RuntimeToolContext | None = None,
    ) -> str:
        """Update a notebook chart block's configuration in place.

        ``config`` is a flat camelCase chart configuration object with an
        explicit ``chartType`` (line, bar, column, area, pie, scatter, dualAxes,
        funnel, heatmap, histogram, box, radar, map), ``title`` and
        ``height``, then the kind's field keys. The block keeps its id,
        position, and data reference - prefer this over delete-and-re-add for
        small changes.

        :param notebook_id: Notebook ID.
        :param block_id: Chart block ID.
        :param config: Flat chart configuration object.
        :param run_context: runtime context.
        """

        async def edit_operation():
            block = self.editor.get_block(block_id)
            if block is None:
                raise ValueError(f"Block {block_id} not found")

            block_root = block.root
            if not isinstance(block_root, ChartBlock) or not isinstance(block_root.data, ChartSpec):
                raise ValueError(f"Block {block_id} is not a chart block")

            chart_config = parse_flat_chart_config(config)
            chart_spec = block_root.data.model_copy(update={"config": chart_config})
            self.editor.edit_block(block_id, BlockData(chart_spec))
            return self.editor.get_block(block_id)

        block, actions, error = await self._handle_operation(
            f"Editing chart block {block_id}",
            self.project_id,
            notebook_id,
            edit_operation,
            run_context=run_context,
        )

        if error or block is None:
            return self._create_result(
                success=False,
                result_class=NotebookBlockResult,
                notebook_id=notebook_id,
                block_id=block_id,
                block=None,
                error=error,
                message=f"Error editing chart block {block_id}",
            )

        return self._create_result(
            success=True,
            result_class=NotebookBlockResult,
            actions=actions,
            notebook_id=notebook_id,
            block_id=block_id,
            block=block,
            error=None,
            message=f"Successfully edited chart block {block_id}",
        )
