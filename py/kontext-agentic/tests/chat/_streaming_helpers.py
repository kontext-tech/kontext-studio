"""Shared fakes for chat streaming tests."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from kontext.schema import AccessLevel, ProjectConfiguration, ProjectModel


def project_model(project_id: uuid.UUID) -> ProjectModel:
    return ProjectModel(
        id=str(project_id),
        project_name="Test Project",
        project_code="test",
        access_level=AccessLevel("Private"),
        configuration=ProjectConfiguration(
            features=[],
            allowed_file_types=[],
        ),
        owner_id=str(uuid.uuid4()),
        is_deleted=False,
    )


class ChatSessionServiceStub:
    def __init__(self, session: Any) -> None:
        self.session = session

    async def get_session(self, session_id: str) -> Any:
        _ = session_id
        return self.session


class RuntimeProvider:
    def __init__(self, chat_session_service: Any = None) -> None:
        self._chat_session_service = chat_session_service

    def get_chat_session_service(self) -> Any:
        return self._chat_session_service


class RuntimeFactory:
    def __init__(self, runtime_provider: RuntimeProvider) -> None:
        self.runtime_provider = runtime_provider
        self.calls: list[tuple[str, dict[str, str]]] = []

    async def create_runtime_provider(
        self,
        *,
        project_id: uuid.UUID | str,
        headers: Mapping[str, str],
    ) -> Any:
        self.calls.append((str(project_id), dict(headers)))
        return self.runtime_provider
