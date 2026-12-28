"""User-editable settings persisted outside the process environment.

The local UI writes settings (for example additional files or folders allowed
for file access) to ``~/.kontext/config.toml`` under the ``[kontext]`` section,
the same file :class:`~kontext.common.config.KontextConfig` documents. Unlike
environment variables, the file reaches a desktop launch, whose server
process is started from a GUI environment that never sees shell exports.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import tomllib
from collections.abc import Iterable
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from kontext.schema import PythonExecutionApprovalMode

_SECTION = "kontext"
_ALLOWED_PATHS_KEY = "allowed_paths"
_DEFAULT_PYTHON_APPROVAL_MODE_KEY = "default_python_execution_approval_mode"


def get_user_config_path() -> Path:
    """Return the user settings file (``~/.kontext/config.toml``)."""
    return Path.home() / ".kontext" / "config.toml"


def _read_document() -> dict[str, Any]:
    path = get_user_config_path()
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _format_toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_format_toml_value(item) for item in value) + "]"
    raise TypeError(f"Unsupported value in user config: {type(value).__name__}")


def _dump_table(lines: list[str], header: str, table: dict[str, Any]) -> None:
    for key, value in table.items():
        if not isinstance(value, dict):
            lines.append(f"{key} = {_format_toml_value(value)}")
    for key, value in table.items():
        if isinstance(value, dict):
            nested = f"{header}.{key}"
            lines.append("")
            lines.append(f"[{nested}]")
            _dump_table(lines, nested, value)


def _dump_document(document: dict[str, Any]) -> str:
    """Serialize the top-level document back to TOML.

    Supports scalars, arrays of scalars, and nested tables so unrelated keys a
    user wrote alongside ``[kontext]`` survive a settings save.
    """
    lines: list[str] = []
    for key, value in document.items():
        if not isinstance(value, dict):
            lines.append(f"{key} = {_format_toml_value(value)}")
    for name, table in document.items():
        if not isinstance(table, dict):
            continue
        if lines:
            lines.append("")
        lines.append(f"[{name}]")
        _dump_table(lines, name, table)
    return "\n".join(lines) + "\n"


def _normalize_entry(entry: str | os.PathLike[str]) -> Path:
    return Path(os.fspath(entry)).expanduser().resolve()


def load_allowed_paths() -> list[Path]:
    """Return the user-configured allowed files and folders from the settings file."""
    section = _read_document().get(_SECTION)
    if not isinstance(section, dict):
        return []
    raw = section.get(_ALLOWED_PATHS_KEY)
    if isinstance(raw, str):
        entries = [entry for entry in raw.split(os.pathsep) if entry.strip()]
    elif isinstance(raw, list):
        entries = [str(entry) for entry in raw if str(entry).strip()]
    else:
        entries = []

    paths: list[Path] = []
    for entry in entries:
        try:
            candidate = _normalize_entry(entry)
        except (OSError, RuntimeError, ValueError):
            continue
        if candidate not in paths:
            paths.append(candidate)
    return paths


def _write_section_value(key: str, value: Any) -> None:
    target = get_user_config_path()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    document = _read_document()
    section = document.get(_SECTION)
    if not isinstance(section, dict):
        section = {}
        document[_SECTION] = section
    section[key] = value

    payload = _dump_document(document)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".config-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def save_allowed_paths(paths: Iterable[str | os.PathLike[str]]) -> list[Path]:
    """Persist *paths* as the user-managed allowed paths and return them."""
    normalized: list[Path] = []
    for entry in paths:
        candidate = _normalize_entry(entry)
        if candidate not in normalized:
            normalized.append(candidate)

    _write_section_value(_ALLOWED_PATHS_KEY, [str(path) for path in normalized])
    return normalized


def load_default_python_execution_approval_mode() -> PythonExecutionApprovalMode:
    """Return the default approval mode for new chats.

    Unknown or missing values fall back to ``always_ask`` so a hand-edited or
    outdated settings file can never silently enable auto execution.
    """
    section = _read_document().get(_SECTION)
    if not isinstance(section, dict):
        return PythonExecutionApprovalMode.ALWAYSASK
    raw = section.get(_DEFAULT_PYTHON_APPROVAL_MODE_KEY)
    try:
        return PythonExecutionApprovalMode(raw)
    except ValueError:
        return PythonExecutionApprovalMode.ALWAYSASK


def save_default_python_execution_approval_mode(
    mode: PythonExecutionApprovalMode | str,
) -> PythonExecutionApprovalMode:
    """Persist the default approval mode for new chats and return it."""
    value = PythonExecutionApprovalMode(mode)
    _write_section_value(_DEFAULT_PYTHON_APPROVAL_MODE_KEY, value.value)
    return value
