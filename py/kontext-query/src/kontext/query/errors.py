"""Shared exceptions for query orchestration."""

from kontext.common.exceptions import KontextError


class QueryServiceError(KontextError):
    """Application-level error with HTTP-style status metadata."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
