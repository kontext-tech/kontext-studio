from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from kontext.api.main import create_app
from kontext.common import user_settings
from kontext.common.utils.path_policy import is_within_allowed_roots
from kontext.data.database import get_engine, get_session_factory

TEST_LAUNCH_TOKEN = "test-launch-token"


def _launch_headers() -> dict[str, str]:
    return {"X-Kontext-Launch-Token": TEST_LAUNCH_TOKEN}


def _clear_db_caches() -> None:
    get_engine.cache_clear()
    get_session_factory.cache_clear()


def _get_local_access_token(client: TestClient) -> str:
    bootstrap_response = client.get("/host/auth/bootstrap", headers=_launch_headers())
    if bootstrap_response.json().get("accessToken"):
        return bootstrap_response.json()["accessToken"]["accessToken"]

    setup_response = client.post(
        "/host/setup",
        json={"firstName": "Local", "lastName": "Tester", "email": "local-tester@example.com"},
        headers=_launch_headers(),
    )
    assert setup_response.status_code == 200
    return setup_response.json()["accessToken"]


@contextmanager
def _local_client(tmp_path: Path, extra_env: dict[str, str] | None = None):
    database_url = f"sqlite:///{tmp_path / 'kontext.db'}"
    env = {
        "KONTEXT_LOCAL_MODE": "true",
        "ENVIRONMENT": "development",
        "KONTEXT_LAKE_PATH": str(tmp_path / "lake"),
        "FILE_STORAGE_PATH": str(tmp_path / "storage"),
        **(extra_env or {}),
    }

    with (
        patch.dict(os.environ, env, clear=True),
        patch(
            "kontext.runtime.local.config.get_local_database_url",
            return_value=database_url,
        ),
        patch(
            "kontext.runtime.local.auth.get_local_jwt_secret",
            return_value="test-local-secret",
        ),
        patch.object(
            user_settings,
            "get_user_config_path",
            return_value=tmp_path / "user-config" / "config.toml",
        ),
    ):
        _clear_db_caches()
        try:
            app = create_app()
            with TestClient(app) as client:
                access_token = _get_local_access_token(client)
                yield client, {"Authorization": f"Bearer {access_token}"}
        finally:
            _clear_db_caches()


def test_file_access_settings_report_storage_root_and_env_paths(tmp_path: Path) -> None:
    env_extra = tmp_path / "env-extra"
    env_extra.mkdir()

    with _local_client(tmp_path, {"KONTEXT_ALLOWED_PATHS": str(env_extra)}) as (
        client,
        headers,
    ):
        response = client.get("/host/settings/file-access", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["storageRoot"] == str((tmp_path / "storage").resolve())
    assert payload["allowedPaths"] == []
    assert payload["environmentPaths"] == [str(env_extra.resolve())]


def test_update_file_access_settings_persists_and_grants_access(tmp_path: Path) -> None:
    granted = tmp_path / "customer-data"
    granted.mkdir()
    database = granted / "sales.sqlite"

    with _local_client(tmp_path) as (client, headers):
        response = client.put(
            "/host/settings/file-access",
            headers=headers,
            json={"allowedPaths": [str(granted), str(granted)]},
        )
        fetched = client.get("/host/settings/file-access", headers=headers)

    assert response.status_code == 200
    assert response.json()["allowedPaths"] == [str(granted.resolve())]
    assert fetched.json()["allowedPaths"] == [str(granted.resolve())]
    assert is_within_allowed_roots(database)


def test_update_file_access_settings_grants_single_file_only(tmp_path: Path) -> None:
    data_dir = tmp_path / "customer-data"
    data_dir.mkdir()
    granted = data_dir / "sales.sqlite"
    granted.write_bytes(b"")
    sibling = data_dir / "other.sqlite"
    sibling.write_bytes(b"")

    with _local_client(tmp_path) as (client, headers):
        response = client.put(
            "/host/settings/file-access",
            headers=headers,
            json={"allowedPaths": [str(granted)]},
        )

    assert response.status_code == 200
    assert response.json()["allowedPaths"] == [str(granted.resolve())]
    assert is_within_allowed_roots(granted)
    assert not is_within_allowed_roots(sibling)


def test_update_file_access_settings_rejects_invalid_paths(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"

    with _local_client(tmp_path) as (client, headers):
        missing_response = client.put(
            "/host/settings/file-access",
            headers=headers,
            json={"allowedPaths": [str(missing)]},
        )
        relative_response = client.put(
            "/host/settings/file-access",
            headers=headers,
            json={"allowedPaths": ["relative/folder"]},
        )
        root_response = client.put(
            "/host/settings/file-access",
            headers=headers,
            json={"allowedPaths": ["/"]},
        )

    assert missing_response.status_code == 400
    assert "does not exist" in missing_response.json()["detail"]
    assert relative_response.status_code == 400
    assert "absolute" in relative_response.json()["detail"]
    assert root_response.status_code == 400
    assert "filesystem root" in root_response.json()["detail"]


def test_code_execution_settings_default_to_always_ask(tmp_path: Path) -> None:
    with _local_client(tmp_path) as (client, headers):
        response = client.get("/host/settings/code-execution", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"defaultPythonExecutionApprovalMode": "always_ask"}


def test_update_code_execution_settings_persists(tmp_path: Path) -> None:
    with _local_client(tmp_path) as (client, headers):
        response = client.put(
            "/host/settings/code-execution",
            headers=headers,
            json={"defaultPythonExecutionApprovalMode": "auto_approve"},
        )
        fetched = client.get("/host/settings/code-execution", headers=headers)

    assert response.status_code == 200
    assert response.json()["defaultPythonExecutionApprovalMode"] == "auto_approve"
    assert fetched.json()["defaultPythonExecutionApprovalMode"] == "auto_approve"
    settings_text = (tmp_path / "user-config" / "config.toml").read_text(encoding="utf-8")
    assert 'default_python_execution_approval_mode = "auto_approve"' in settings_text


def test_update_code_execution_settings_rejects_unknown_mode(tmp_path: Path) -> None:
    with _local_client(tmp_path) as (client, headers):
        response = client.put(
            "/host/settings/code-execution",
            headers=headers,
            json={"defaultPythonExecutionApprovalMode": "sometimes"},
        )

    assert response.status_code == 422


def test_sample_data_settings_report_pinned_dataset_and_profiles(tmp_path: Path) -> None:
    with _local_client(tmp_path) as (client, headers):
        response = client.get("/host/settings/sample-data", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["datasetVersion"] == "1.0.0"
    assert payload["releaseTag"] == "banking-test-data-v1.0.0"
    assert payload["sampleProjectCode"] == "synthetic-banking-test"
    assert payload["sampleProjectName"] == "Synthetic Banking Test Dataset sample"
    profiles = {item["profile"]: item for item in payload["profiles"]}
    assert set(profiles) == {"smoke", "standard"}
    assert profiles["standard"]["state"] == "not_downloaded"
    assert profiles["standard"]["installed"] is False
    assert profiles["standard"]["path"].endswith("/standard/banking.duckdb")


def test_sample_data_restore_and_download_endpoints(tmp_path: Path) -> None:
    with _local_client(tmp_path) as (client, headers):
        with patch(
            "kontext.runtime.local.sample_project.seed_sample_project",
            return_value={"project_id": "sample-project-id"},
        ) as seed_default:
            restore = client.post("/host/settings/sample-data/restore", headers=headers)

        with patch(
            "kontext.runtime.local.sample_project.seed_sample_project",
            return_value={"project_id": "sample-project-id"},
        ) as seed_profile:
            restore_profile = client.post(
                "/host/settings/sample-data/restore",
                headers=headers,
                json={"profile": "standard"},
            )

        with patch(
            "kontext.runtime.local.sample_project.start_dataset_download",
            return_value={"profile": "standard"},
        ) as start_download:
            download = client.post(
                "/host/settings/sample-data/datasets/download",
                headers=headers,
                json={"profile": "standard"},
            )
        invalid = client.post(
            "/host/settings/sample-data/datasets/download",
            headers=headers,
            json={"profile": "large"},
        )
        with patch(
            "kontext.runtime.local.sample_project.seed_sample_project",
            return_value=None,
        ):
            unavailable = client.post("/host/settings/sample-data/restore", headers=headers)
            unavailable_profile = client.post(
                "/host/settings/sample-data/restore",
                headers=headers,
                json={"profile": "standard"},
            )

    assert restore.status_code == 200
    assert restore_profile.status_code == 200
    seed_default.assert_called_once_with(force=True, dataset_profile=None)
    seed_profile.assert_called_once_with(force=True, dataset_profile="standard")
    assert download.status_code == 202
    start_download.assert_called_once_with("standard")
    assert invalid.status_code == 422
    assert unavailable.status_code == 400
    assert unavailable_profile.status_code == 400
    assert "standard dataset profile is not available" in unavailable_profile.json()["detail"]
