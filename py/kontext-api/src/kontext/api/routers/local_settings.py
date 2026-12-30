"""Local-only user settings endpoints.

Mounted only by the local platform composition (see
``register_local_platform_routers``). Settings written here persist in
``~/.kontext/config.toml``, which the path policy reads on every check, so a
change applies immediately in-process and to subsequently spawned kernel
children.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from fastapi import APIRouter, Depends

from kontext.account import UserProfile
from kontext.common.constants.env_vars import StorageEnvVars
from kontext.common.exceptions import BadRequestError
from kontext.common.user_settings import (
    load_allowed_paths,
    load_default_python_execution_approval_mode,
    save_allowed_paths,
    save_default_python_execution_approval_mode,
)
from kontext.common.utils.file_storage import get_file_storage_path
from kontext.schema import (
    CodeExecutionSettings,
    DownloadDatasetRequest,
    FileAccessSettings,
    RestoreSampleProjectRequest,
    SampleDataSettings,
    UpdateCodeExecutionSettingsRequest,
    UpdateFileAccessSettingsRequest,
)

from ..dependencies.local_auth import get_current_user

router = APIRouter(prefix="/host/settings", tags=["Settings"])

_CURRENT_USER_DEP = Depends(get_current_user)


def _environment_allowed_paths() -> list[str]:
    raw = os.getenv(StorageEnvVars.ALLOWED_PATHS)
    if not raw:
        return []
    paths: list[str] = []
    for entry in raw.split(os.pathsep):
        if not entry.strip():
            continue
        resolved = str(Path(entry).expanduser().resolve())
        if resolved not in paths:
            paths.append(resolved)
    return paths


def _current_file_access_settings() -> FileAccessSettings:
    return FileAccessSettings(
        storage_root=str(Path(get_file_storage_path()).expanduser().resolve()),
        allowed_paths=[str(path) for path in load_allowed_paths()],
        environment_paths=_environment_allowed_paths(),
    )


def _validate_granted_path(entry: str) -> Path:
    """Validate one grant: an existing file or directory, never the root.

    A directory grants its whole subtree; a file grants only that file.
    """
    candidate = Path(entry).expanduser()
    if not candidate.is_absolute():
        raise BadRequestError(f"'{entry}' must be an absolute path.")
    if not candidate.exists():
        raise BadRequestError(f"Path '{candidate}' does not exist.")
    if not (candidate.is_dir() or candidate.is_file()):
        raise BadRequestError(f"Path '{candidate}' is not a file or folder.")
    resolved = candidate.resolve()
    if resolved == Path(resolved.anchor):
        raise BadRequestError("Granting the filesystem root is not allowed.")
    return resolved


@router.get("/file-access", response_model=FileAccessSettings)
async def get_file_access_settings(
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> FileAccessSettings:
    del current_user
    return _current_file_access_settings()


@router.put("/file-access", response_model=FileAccessSettings)
async def update_file_access_settings(
    payload: UpdateFileAccessSettingsRequest,
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> FileAccessSettings:
    del current_user
    validated: list[Path] = []
    for entry in payload.allowed_paths:
        resolved = _validate_granted_path(entry)
        if resolved not in validated:
            validated.append(resolved)

    await asyncio.to_thread(save_allowed_paths, validated)
    return _current_file_access_settings()


def _current_code_execution_settings() -> CodeExecutionSettings:
    return CodeExecutionSettings(
        default_python_execution_approval_mode=load_default_python_execution_approval_mode(),
    )


@router.get("/code-execution", response_model=CodeExecutionSettings)
async def get_code_execution_settings(
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> CodeExecutionSettings:
    del current_user
    return _current_code_execution_settings()


@router.put("/code-execution", response_model=CodeExecutionSettings)
async def update_code_execution_settings(
    payload: UpdateCodeExecutionSettingsRequest,
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> CodeExecutionSettings:
    del current_user
    await asyncio.to_thread(
        save_default_python_execution_approval_mode,
        payload.default_python_execution_approval_mode,
    )
    return _current_code_execution_settings()


def _current_sample_data_settings() -> SampleDataSettings:
    from kontext.runtime.local.sample_project import sample_data_settings

    return SampleDataSettings.model_validate(sample_data_settings())


@router.get("/sample-data", response_model=SampleDataSettings)
async def get_sample_data_settings(
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> SampleDataSettings:
    del current_user
    return _current_sample_data_settings()


@router.post("/sample-data/restore", response_model=SampleDataSettings)
async def restore_sample_project(
    payload: RestoreSampleProjectRequest | None = None,
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> SampleDataSettings:
    del current_user
    from kontext.runtime.local.sample_project import seed_sample_project

    dataset_profile = (
        payload.profile.value if payload is not None and payload.profile is not None else None
    )
    try:
        marker = await asyncio.to_thread(
            seed_sample_project,
            force=True,
            dataset_profile=dataset_profile,
        )
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc
    if marker is None:
        if dataset_profile is not None:
            raise BadRequestError(
                f"The {dataset_profile} dataset profile is not available. Download it first."
            )
        raise BadRequestError(
            "No local profile or installed sample dataset is available. "
            "Download the standard dataset first."
        )
    return _current_sample_data_settings()


@router.post(
    "/sample-data/datasets/download",
    response_model=SampleDataSettings,
    status_code=202,
)
async def download_sample_dataset(
    payload: DownloadDatasetRequest,
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> SampleDataSettings:
    del current_user
    from kontext.runtime.local.sample_project import start_dataset_download

    profile = payload.profile.value if payload.profile is not None else "standard"
    try:
        start_dataset_download(profile)
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc
    return _current_sample_data_settings()
