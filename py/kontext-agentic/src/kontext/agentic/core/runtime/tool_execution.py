"""Tool surface building, validation, invocation, and result serialization."""

from __future__ import annotations

import inspect
import json
import logging
import types
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Union, get_args, get_origin, get_type_hints

from pydantic import BaseModel

from kontext.agentic.core.artifacts import link_artifact_to_session
from kontext.agentic.core.context import RuntimeToolContextProtocol
from kontext.agentic.core.shared_session_store import SharedSessionStore
from kontext.agentic.core.spec import AgentTool
from kontext.agentic.core.tool_schemas import render_tool_schema
from kontext.agentic.core.toolkits import ToolCallable, Toolkit
from kontext.agentic.core.tools import get_declared_tool_meta
from kontext.common.contracts import ModelToolSchema, ToolResultPart
from kontext.common.protocols import AgentRuntimeProviderProtocol
from kontext.schema import (
    ArtifactType,
    CodeImageRefOutput,
    PythonExecutionResult,
    ToolCall,
)

logger = logging.getLogger(__name__)

__all__ = [
    "RuntimeToolContextImpl",
    "ToolBinding",
    "ToolExecutionRecord",
    "build_tool_bindings",
    "collect_tool_callables",
    "execute_tool_call",
    "model_tool_schemas",
    "process_tool_output_artifacts",
    "resume_tool_result_parts",
    "tool_argument_error",
]


@dataclass(slots=True)
class RuntimeToolContextImpl:
    """Runtime implementation of the ``RuntimeToolContextProtocol`` protocol."""

    session_state: dict[str, Any] | None


@dataclass(frozen=True)
class ToolBinding:
    name: str
    description: str
    parameters: dict[str, Any]
    strict: bool
    callable: ToolCallable | None


@dataclass
class ToolExecutionRecord:
    tool_call_id: str
    tool_name: str
    tool_args: dict[str, Any] | None
    result: str | None = None
    tool_call_error: str | None = None
    result_is_error: bool = False


def collect_tool_callables(tools: Sequence[AgentTool]) -> list[ToolCallable]:
    callables: list[ToolCallable] = []
    for tool in tools:
        if isinstance(tool, Toolkit):
            callables.extend(tool.get_tool_callables())
        elif callable(tool):
            callables.append(tool)
    return callables


def build_tool_bindings(tools: Sequence[AgentTool]) -> list[ToolBinding]:
    """Render neutral tool callables into model-facing bindings."""
    bindings: list[ToolBinding] = []
    for tool_callable in collect_tool_callables(tools):
        meta = get_declared_tool_meta(tool_callable)
        name = meta.name if meta is not None else getattr(tool_callable, "__name__", "tool")
        strict = meta.strict if meta is not None else False
        description = meta.description if meta is not None else None
        schema = render_tool_schema(tool_callable, strict=strict, description=description)
        bindings.append(
            ToolBinding(
                name=name,
                description=str(schema.get("description") or ""),
                parameters=dict(schema.get("parameters") or {"type": "object", "properties": {}}),
                strict=strict,
                callable=tool_callable,
            )
        )
    return bindings


def model_tool_schemas(bindings: Sequence[ToolBinding]) -> tuple[ModelToolSchema, ...]:
    return tuple(
        ModelToolSchema(
            name=binding.name,
            description=binding.description,
            parameters=binding.parameters,
            strict=binding.strict,
        )
        for binding in bindings
    )


def _is_runtime_context_annotation(annotation: object) -> bool:
    if annotation is RuntimeToolContextProtocol:
        return True
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        return any(_is_runtime_context_annotation(arg) for arg in get_args(annotation))
    return False


def _coerce_argument(value: Any, hint: Any) -> Any:
    """Coerce JSON-decoded tool arguments into Pydantic-typed parameters.

    Models send plain dicts/lists for nested parameters; tool signatures that
    annotate a Pydantic model previously received the raw dict and failed on
    attribute access (e.g. ``metadata.model_dump``).
    """
    if hint is inspect.Parameter.empty or hint is Any:
        return value

    origin = get_origin(hint)
    if origin is Annotated:
        args = get_args(hint)
        return _coerce_argument(value, args[0]) if args else value
    if origin in (Union, types.UnionType):
        for candidate in get_args(hint):
            if candidate is type(None):
                continue
            coerced = _coerce_argument(value, candidate)
            if coerced is not value:
                return coerced
        return value
    if isinstance(hint, type) and issubclass(hint, BaseModel):
        if isinstance(value, hint):
            return value
        if isinstance(value, dict):
            try:
                return hint.model_validate(value)
            except Exception:
                return value
        return value
    if origin in (list, tuple, set, frozenset) and isinstance(value, (list, tuple)):
        args = get_args(hint)
        if not args:
            return value
        coerced_items = [_coerce_argument(item, args[0]) for item in value]
        if isinstance(value, tuple):
            return tuple(coerced_items)
        return coerced_items
    return value


def _prepare_arguments(
    tool_callable: ToolCallable,
    arguments: dict[str, Any],
    runtime_ctx: RuntimeToolContextImpl,
) -> dict[str, Any]:
    try:
        signature = inspect.signature(tool_callable)
    except (TypeError, ValueError):
        return dict(arguments)
    try:
        hints = get_type_hints(tool_callable, include_extras=True)
    except Exception:
        hints = {}
    prepared = dict(arguments)
    for param_name, parameter in signature.parameters.items():
        if parameter.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        hint = hints.get(param_name, parameter.annotation)
        if param_name == "run_context" or _is_runtime_context_annotation(hint):
            prepared[param_name] = runtime_ctx
        elif param_name in prepared:
            prepared[param_name] = _coerce_argument(prepared[param_name], hint)
    return prepared


def tool_argument_error(
    tool_name: str, tool_callable: ToolCallable, arguments: dict[str, Any]
) -> str | None:
    """Return a structured error message when the model omitted/invalidated args."""
    try:
        signature = inspect.signature(tool_callable)
    except (TypeError, ValueError):
        return None
    try:
        signature.bind(**arguments)
        return None
    except TypeError:
        try:
            bound = signature.bind_partial(**arguments)
        except TypeError:
            return f"Invalid arguments for {tool_name}"
        missing = [
            name
            for name, parameter in signature.parameters.items()
            if parameter.kind
            in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            )
            and parameter.default is inspect.Signature.empty
            and name not in bound.arguments
        ]
        if missing:
            return f"Missing required arguments for {tool_name}: {', '.join(missing)}"
        return f"Invalid arguments for {tool_name}"


def serialize_tool_error(tool_callable: ToolCallable, message: str) -> str:
    """Serialize a tool-argument failure in the tool's own result shape."""
    meta = get_declared_tool_meta(tool_callable)
    result_class = meta.result_class if meta else None
    candidates = result_class if isinstance(result_class, tuple) else (result_class,)

    payload: dict[str, Any] = {"success": False, "message": message}
    if any(
        isinstance(getattr(candidate, "model_fields", None), dict)
        and "error" in candidate.model_fields
        for candidate in candidates
        if candidate is not None
    ):
        payload["error"] = message

    for candidate in candidates:
        if candidate is None or not hasattr(candidate, "model_validate"):
            continue
        try:
            result = candidate.model_validate(payload)
            return result.model_dump_json(by_alias=True, exclude_none=True)
        except Exception:
            continue

    payload.setdefault("error", message)
    return json.dumps(payload)


def serialize_tool_result(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    model_dump_json = getattr(value, "model_dump_json", None)
    if callable(model_dump_json):
        return str(model_dump_json(by_alias=True, exclude_unset=True))
    if isinstance(value, (dict, list, int, float, bool)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


async def execute_tool_call(
    *,
    binding: ToolBinding,
    tool_call_id: str,
    arguments: dict[str, Any],
    runtime_ctx: RuntimeToolContextImpl,
) -> ToolExecutionRecord:
    """Validate and invoke one tool callable; failures become structured results."""
    record = ToolExecutionRecord(
        tool_call_id=tool_call_id,
        tool_name=binding.name,
        tool_args=arguments,
    )
    tool_callable = binding.callable
    if tool_callable is None:
        record.tool_call_error = f"Tool '{binding.name}' is not executable"
        return record
    prepared = _prepare_arguments(tool_callable, arguments, runtime_ctx)
    argument_error = tool_argument_error(binding.name, tool_callable, prepared)
    if argument_error is not None:
        record.result = serialize_tool_error(tool_callable, argument_error)
        record.result_is_error = True
        return record
    try:
        value = tool_callable(**prepared)
        if inspect.isawaitable(value):
            value = await value  # type: ignore[misc]
        record.result = serialize_tool_result(value)
    except Exception as exc:
        record.tool_call_error = str(exc) or type(exc).__name__
    return record


def _serialize_resume_result(output: ToolCall) -> tuple[str, bool]:
    if output.tool_call_error:
        return (
            json.dumps({"success": False, "error": output.tool_call_error}, ensure_ascii=False),
            True,
        )
    if output.result is None:
        return "", False
    root = output.result.root
    if isinstance(root, str):
        return root, False
    return output.result.model_dump_json(by_alias=True, exclude_unset=True), False


def resume_tool_result_parts(outputs: Sequence[ToolCall]) -> list[ToolResultPart]:
    """Convert client resume payloads into neutral tool-result parts."""
    parts: list[ToolResultPart] = []
    for output in outputs:
        if not output.tool_call_id:
            continue
        content, is_error = _serialize_resume_result(output)
        parts.append(
            ToolResultPart(
                tool_call_id=output.tool_call_id,
                tool_name=output.tool_name or "",
                content=content,
                is_error=is_error,
            )
        )
    return parts


async def process_tool_output_artifacts(
    *,
    project_id: str,
    runtime_provider: AgentRuntimeProviderProtocol | None,
    session_id: str | None,
    session_state: dict[str, Any] | None,
    tool_outputs: Sequence[ToolCall],
) -> None:
    """Register artifacts (saved tables, generated images) from HITL resume results."""
    if not session_id:
        return
    for output in tool_outputs:
        if not output.result or not output.result.root:
            continue
        result = output.result.root
        if not isinstance(result, PythonExecutionResult):
            continue
        for saved in result.saved_tables or []:
            try:
                store = SharedSessionStore.from_session_state(session_state)
                if store is not None:
                    store.upsert_artifact_descriptor(
                        artifact_id=saved.data_table_id,
                        artifact_type=ArtifactType.DATATABLE,
                        title=saved.title or "Python Result",
                        row_count=saved.row_count,
                    )
                chat_session_service = (
                    runtime_provider.get_chat_session_service()
                    if runtime_provider is not None
                    else None
                )
                await link_artifact_to_session(
                    project_id=project_id,
                    session_id=session_id,
                    artifact_id=saved.data_table_id,
                    artifact_type=ArtifactType.DATATABLE,
                    title=saved.title or "Python Result",
                    meta=({"row_count": saved.row_count} if saved.row_count is not None else None),
                    session_state=session_state,
                    chat_session_service=chat_session_service,
                    provenance=result.provenance,
                )
            except Exception:
                logger.warning(
                    "Failed to register saved table %s in shared session state",
                    saved.data_table_id,
                    exc_info=True,
                )
        for exec_output in result.outputs:
            instance = exec_output.root if hasattr(exec_output, "root") else exec_output
            if not isinstance(instance, CodeImageRefOutput):
                continue
            try:
                chat_session_service = (
                    runtime_provider.get_chat_session_service()
                    if runtime_provider is not None
                    else None
                )
                await link_artifact_to_session(
                    project_id=project_id,
                    session_id=session_id,
                    artifact_id=instance.file_id,
                    artifact_type=ArtifactType.IMAGE,
                    title=instance.name or "Generated Image",
                    meta={
                        "mime_type": instance.mime_type,
                        "image_url": instance.image_url,
                        "tool_call_id": output.tool_call_id,
                        "name": instance.name,
                    },
                    session_state=session_state,
                    chat_session_service=chat_session_service,
                )
            except Exception:
                logger.warning(
                    "Failed to link image artifact %s",
                    instance.file_id,
                    exc_info=True,
                )
