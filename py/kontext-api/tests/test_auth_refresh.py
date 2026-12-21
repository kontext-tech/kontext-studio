"""The local refresh endpoint must fail closed without a launch token."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from kontext.api.main import create_app
from kontext.data.database import get_engine, get_session_factory


@contextmanager
def _client(tmp_path: Path) -> Iterator[TestClient]:
    database_url = f"sqlite:///{tmp_path / 'kontext.db'}"
    with (
        patch.dict(
            os.environ,
            {
                "KONTEXT_LOCAL_MODE": "true",
                "ENVIRONMENT": "development",
                "KONTEXT_LAKE_PATH": str(tmp_path / "lake"),
            },
            clear=True,
        ),
        patch(
            "kontext.runtime.local.config.get_local_database_url",
            return_value=database_url,
        ),
        patch(
            "kontext.runtime.local.auth.get_local_jwt_secret",
            return_value="test-local-secret",
        ),
    ):
        get_engine.cache_clear()
        get_session_factory.cache_clear()
        try:
            yield TestClient(create_app())
        finally:
            get_engine.cache_clear()
            get_session_factory.cache_clear()


def test_host_refresh_without_launch_token_is_unauthorized(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        response = client.post("/host/auth/refresh")

    assert response.status_code == 401
    assert "launch token" in response.json()["detail"].lower()


def test_legacy_top_level_auth_route_is_removed(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        response = client.post("/auth/refresh")

    assert response.status_code == 404
