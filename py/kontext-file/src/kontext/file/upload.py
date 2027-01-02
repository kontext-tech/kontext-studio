"""Upload protocols and in-memory payload helpers for the file domain."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from kontext.schema import FileFormatType

logger = logging.getLogger(__name__)


@runtime_checkable
class UploadFileProtocol(Protocol):
    """Protocol for uploadable files (compatible with FastAPI UploadFile)."""

    filename: str | None
    content_type: str | None

    async def read(self) -> bytes: ...


class InMemoryUploadFile:
    """UploadFile backed by in-memory bytes (notebooks, charts, inline data)."""

    def __init__(self, filename: str, content: bytes, content_type: str = "application/json"):
        self.filename: str | None = filename
        self.content = content
        self.content_type: str | None = content_type

    async def read(self) -> bytes:
        return self.content


@dataclass
class FileData:
    """Pre-read file data for upload."""

    filename: str
    content: bytes
    content_type: str
    file_type: FileFormatType
    prefix: str = ""


@dataclass
class StorageUploadResult:
    """Result of uploading a file to storage."""

    filename: str
    uri: str
    size: int
    content_type: str
    file_type: FileFormatType
    prefix: str = ""
