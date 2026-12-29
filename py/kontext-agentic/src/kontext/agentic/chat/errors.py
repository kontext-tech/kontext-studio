"""Errors for chat-session application workflows."""

from kontext.common.exceptions import KontextError


class ChatServiceError(KontextError):
    """Transport-agnostic error for chat-session workflows."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
