from __future__ import annotations

from pathlib import Path

import pytest

from kontext.common import user_settings
from kontext.common.utils.path_policy import ensure_within_allowed_roots, get_allowed_roots
from kontext.schema import PythonExecutionApprovalMode


@pytest.fixture()
def settings_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    target = tmp_path / "config" / "config.toml"
    monkeypatch.setattr(user_settings, "get_user_config_path", lambda: target)
    monkeypatch.setenv("FILE_STORAGE_PATH", str(tmp_path / "storage"))
    monkeypatch.delenv("KONTEXT_ALLOWED_PATHS", raising=False)
    return target


def test_load_allowed_paths_returns_empty_without_file(settings_path: Path) -> None:
    assert not settings_path.exists()
    assert user_settings.load_allowed_paths() == []


def test_save_and_load_allowed_paths_round_trip(settings_path: Path, tmp_path: Path) -> None:
    granted = tmp_path / "data"
    granted.mkdir()

    saved = user_settings.save_allowed_paths([str(granted), f"{granted}/"])

    assert saved == [granted.resolve()]
    assert user_settings.load_allowed_paths() == [granted.resolve()]
    assert settings_path.read_text(encoding="utf-8").strip() == (
        '[kontext]\nallowed_paths = ["' + str(granted.resolve()) + '"]'
    )


def test_save_allowed_paths_preserves_unrelated_settings(
    settings_path: Path, tmp_path: Path
) -> None:
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        'log_level = "DEBUG"\n\n[kontext]\nlake_path = "/data/lake"\n',
        encoding="utf-8",
    )
    granted = tmp_path / "data"
    granted.mkdir()

    user_settings.save_allowed_paths([granted])

    document = settings_path.read_text(encoding="utf-8")
    assert 'log_level = "DEBUG"' in document
    assert 'lake_path = "/data/lake"' in document
    assert user_settings.load_allowed_paths() == [granted.resolve()]


def test_load_allowed_paths_ignores_corrupt_file(settings_path: Path) -> None:
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text("this is not toml = [", encoding="utf-8")

    assert user_settings.load_allowed_paths() == []


def test_allowed_roots_include_user_granted_paths(settings_path: Path, tmp_path: Path) -> None:
    granted = tmp_path / "data"
    granted.mkdir()
    user_settings.save_allowed_paths([granted])

    assert granted.resolve() in get_allowed_roots()
    assert (
        ensure_within_allowed_roots(granted / "sales.sqlite") == granted.resolve() / "sales.sqlite"
    )


def test_single_file_grant_allows_only_that_file(settings_path: Path, tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    granted = data / "sales.sqlite"
    granted.write_bytes(b"")
    sibling = data / "secrets.sqlite"
    sibling.write_bytes(b"")

    user_settings.save_allowed_paths([granted])

    assert granted.resolve() in get_allowed_roots()
    assert ensure_within_allowed_roots(granted) == granted.resolve()
    with pytest.raises(PermissionError):
        ensure_within_allowed_roots(sibling)


def test_denied_error_carries_path_and_allowed_roots(settings_path: Path, tmp_path: Path) -> None:
    denied = tmp_path / "elsewhere" / "sales.sqlite"

    with pytest.raises(Exception) as exc_info:
        ensure_within_allowed_roots(denied)

    error = exc_info.value
    assert isinstance(error, PermissionError)
    assert getattr(error, "path", None) == denied.resolve()
    assert getattr(error, "allowed_roots", ()) == get_allowed_roots()


def test_save_allowed_paths_preserves_nested_tables(settings_path: Path, tmp_path: Path) -> None:
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        "[kontext.deep]\nflag = true\n\n[other]\nvalue = 1\n", encoding="utf-8"
    )
    granted = tmp_path / "data"
    granted.mkdir()

    user_settings.save_allowed_paths([granted])

    document = settings_path.read_text(encoding="utf-8")
    assert "[kontext.deep]" in document
    assert "[other]" in document
    assert user_settings.load_allowed_paths() == [granted.resolve()]


def test_load_default_python_execution_approval_mode_defaults_to_always_ask(
    settings_path: Path,
) -> None:
    assert not settings_path.exists()
    assert (
        user_settings.load_default_python_execution_approval_mode()
        is PythonExecutionApprovalMode.ALWAYSASK
    )


def test_save_and_load_default_python_execution_approval_mode_round_trip(
    settings_path: Path,
) -> None:
    saved = user_settings.save_default_python_execution_approval_mode("auto_approve")

    assert saved is PythonExecutionApprovalMode.AUTOAPPROVE
    assert (
        user_settings.load_default_python_execution_approval_mode()
        is PythonExecutionApprovalMode.AUTOAPPROVE
    )
    assert (
        settings_path.read_text(encoding="utf-8").strip()
        == '[kontext]\ndefault_python_execution_approval_mode = "auto_approve"'
    )


def test_load_default_python_execution_approval_mode_ignores_invalid_value(
    settings_path: Path,
) -> None:
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        '[kontext]\ndefault_python_execution_approval_mode = "bogus"\n',
        encoding="utf-8",
    )

    assert (
        user_settings.load_default_python_execution_approval_mode()
        is PythonExecutionApprovalMode.ALWAYSASK
    )


def test_default_approval_mode_and_allowed_paths_coexist(
    settings_path: Path, tmp_path: Path
) -> None:
    granted = tmp_path / "data"
    granted.mkdir()

    user_settings.save_default_python_execution_approval_mode(
        PythonExecutionApprovalMode.AUTOAPPROVE
    )
    user_settings.save_allowed_paths([granted])

    assert user_settings.load_allowed_paths() == [granted.resolve()]
    assert (
        user_settings.load_default_python_execution_approval_mode()
        is PythonExecutionApprovalMode.AUTOAPPROVE
    )
