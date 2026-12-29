"""Tests for kernel child resource limits.

The important regression here is RLIMIT_NPROC: it is enforced per real UID, so
an absolute cap can sit below the number of tasks a shared user (for example a
CI account) already owns, causing the kernel to die during startup with
``can't start new thread``. The cap must be relative to current usage.

Caps are resolved in the parent and applied by the harness after exec; the
parent must never pass a ``preexec_fn`` to ``Popen`` (Python callbacks between
fork/exec segfault in a multithreaded supervisor).
"""

from __future__ import annotations

from unittest import mock

from kontext.kernel import limits as limits_module
from kontext.kernel.limits import (
    _NPROC_HEADROOM,
    ProcessLimits,
    _count_user_tasks,
    child_limit_config,
    popen_limit_kwargs,
)


def test_count_user_tasks_returns_none_without_proc() -> None:
    """Platforms without /proc (macOS) must skip the NPROC cap."""
    with mock.patch.object(limits_module, "Path") as path_cls:
        path_cls.return_value.is_dir.return_value = False
        assert _count_user_tasks() is None


def test_count_user_tasks_counts_current_uid_pids() -> None:
    if not limits_module.Path("/proc").is_dir():  # pragma: no cover - non-Linux
        return

    count = _count_user_tasks()
    assert count is not None
    assert count >= 1


def test_child_limit_config_skips_nproc_when_count_unavailable() -> None:
    """When the task count is unknown, the NPROC limit must not be applied."""
    with mock.patch.object(limits_module, "_count_user_tasks", return_value=None):
        config = child_limit_config(ProcessLimits())

    assert config["nproc"] is None


def test_child_limit_config_sets_nproc_above_current_usage() -> None:
    """The cap must leave headroom above the caller's current task count."""
    with mock.patch.object(limits_module, "_count_user_tasks", return_value=1000):
        config = child_limit_config(ProcessLimits())

    assert config["nproc"] == 1000 + _NPROC_HEADROOM


def test_child_limit_config_skips_memory_cap_on_darwin(monkeypatch) -> None:
    monkeypatch.setattr(limits_module.sys, "platform", "darwin")
    with mock.patch.object(limits_module, "_count_user_tasks", return_value=None):
        config = child_limit_config(ProcessLimits(memory_limit_mb=512))

    assert config["memory_limit_bytes"] is None


def test_popen_limit_kwargs_never_uses_preexec_fn() -> None:
    kwargs = popen_limit_kwargs(ProcessLimits())

    assert "preexec_fn" not in kwargs
    if limits_module.os.name != "nt":
        assert kwargs.get("start_new_session") is True
