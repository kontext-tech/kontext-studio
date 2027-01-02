"""Tests for CORS handling on unhandled 500s (ServerErrorMiddleware)."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from kontext.api.exception_handlers import register_exception_handlers
from kontext.common.exceptions import NotFoundError
from kontext.common.utils.path_policy import PathAccessDeniedError


def _app_with_boom(*, cors_origins: list[str]) -> TestClient:
    app = FastAPI()
    register_exception_handlers(
        app,
        logger=logging.getLogger("test"),
        include_error_details=True,
        cors_origins=cors_origins,
        cors_allow_credentials=True,
    )

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("kaboom")

    return TestClient(app, raise_server_exceptions=False)


def test_unhandled_500_includes_cors_headers_for_allowed_origin() -> None:
    client = _app_with_boom(cors_origins=["http://localhost:8002"])

    response = client.get("/boom", headers={"Origin": "http://localhost:8002"})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == "http://localhost:8002"
    assert response.headers["access-control-allow-credentials"] == "true"
    # One error shape everywhere: problem+json, internals gated by mode.
    assert response.headers["content-type"].startswith("application/problem+json")
    payload = response.json()
    assert payload["type"] == "InternalServerError"
    assert payload["detail"] == "kaboom"  # include_error_details=True in this app


def test_unhandled_500_omits_cors_headers_for_disallowed_origin() -> None:
    client = _app_with_boom(cors_origins=["http://localhost:8002"])

    response = client.get("/boom", headers={"Origin": "http://evil.example"})

    assert response.status_code == 500
    assert "access-control-allow-origin" not in response.headers


def test_path_access_denied_returns_structured_403() -> None:
    app = FastAPI()
    register_exception_handlers(
        app,
        logger=logging.getLogger("test"),
        include_error_details=True,
    )

    @app.get("/denied")
    async def denied() -> None:
        raise PathAccessDeniedError(
            "Path '/secret/sales.sqlite' is outside the allowed Kontext storage roots.",
            path=Path("/secret/sales.sqlite"),
            allowed_roots=(Path("/allowed"),),
        )

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/denied")

    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/problem+json")
    payload = response.json()
    assert payload["type"] == "PathAccessDenied"
    assert payload["title"] == "Path Access Denied"
    assert payload["path"] == "/secret/sales.sqlite"
    assert payload["allowedRoots"] == ["/allowed"]


def test_path_access_denied_localizes_messages_for_accept_language() -> None:
    app = FastAPI()
    register_exception_handlers(
        app,
        logger=logging.getLogger("test"),
        include_error_details=True,
    )

    @app.get("/denied")
    async def denied() -> None:
        raise PathAccessDeniedError(
            "Path '/secret/sales.sqlite' is outside the allowed Kontext storage roots.",
            path=Path("/secret/sales.sqlite"),
            allowed_roots=(Path("/allowed"),),
        )

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/denied", headers={"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})

    assert response.status_code == 403
    payload = response.json()
    assert payload["title"] == "路径访问被拒绝"
    assert payload["detail"] == "路径“/secret/sales.sqlite”不在允许的 Kontext 存储根目录内。"
    assert payload["path"] == "/secret/sales.sqlite"


def test_kontext_error_localizes_title_and_detail() -> None:
    app = FastAPI()
    register_exception_handlers(
        app,
        logger=logging.getLogger("test"),
        include_error_details=True,
    )

    @app.get("/missing")
    async def missing() -> None:
        raise NotFoundError("Chat session not found")

    client = TestClient(app, raise_server_exceptions=False)
    localized = client.get("/missing", headers={"Accept-Language": "zh-CN"})
    assert localized.status_code == 404
    assert localized.json()["title"] == "未找到"
    assert localized.json()["detail"] == "未找到对话会话"

    default = client.get("/missing")
    assert default.json()["title"] == "Not Found"
    assert default.json()["detail"] == "Chat session not found"


def test_http_exception_localizes_string_details_and_keeps_shape() -> None:
    app = FastAPI()
    register_exception_handlers(
        app,
        logger=logging.getLogger("test"),
        include_error_details=True,
    )

    @app.get("/http-error")
    async def http_error() -> None:
        raise HTTPException(status_code=400, detail="Project context required")

    client = TestClient(app, raise_server_exceptions=False)
    localized = client.get("/http-error", headers={"Accept-Language": "zh-CN"})
    assert localized.status_code == 400
    assert localized.json() == {"detail": "需要项目上下文"}

    default = client.get("/http-error")
    assert default.json() == {"detail": "Project context required"}


def test_http_exception_localizes_default_status_phrases() -> None:
    app = FastAPI()
    register_exception_handlers(
        app,
        logger=logging.getLogger("test"),
        include_error_details=True,
    )

    client = TestClient(app, raise_server_exceptions=False)
    not_found = client.get("/does-not-exist", headers={"Accept-Language": "zh-CN"})
    assert not_found.status_code == 404
    assert not_found.json() == {"detail": "未找到"}
