"""Provider-error normalization shared by the model clients."""

from __future__ import annotations

from kontext.common.contracts import ModelErrorKind, ModelFailed

_CONTEXT_OVERFLOW_MARKERS = (
    "context length",
    "context_length_exceeded",
    "context window",
    "maximum context",
    "too many tokens",
    "prompt is too long",
    "input is too long",
    "input length",
    "exceeds the maximum number of tokens",
    "exceeds the model's maximum",
    "reduce the length of the messages",
    "token limit",
)

_AUTH_STATUS = frozenset({401, 403})
_TRANSIENT_STATUS = frozenset({408, 409, 425, 500, 502, 503, 504, 529})
_TRANSIENT_EXCEPTION_NAMES = frozenset(
    {
        "APIConnectionError",
        "APITimeoutError",
        "ConnectError",
        "ConnectTimeout",
        "ReadError",
        "ReadTimeout",
        "RemoteProtocolError",
        "TimeoutError",
        "TimeoutException",
    }
)


def is_context_overflow(message: str, *, code: str | None = None) -> bool:
    haystack = f"{message} {code or ''}".lower()
    return any(marker in haystack for marker in _CONTEXT_OVERFLOW_MARKERS)


def classify_failure(
    *,
    status_code: int | None = None,
    message: str = "",
    code: str | None = None,
    exception_name: str | None = None,
) -> ModelErrorKind:
    """Map a provider failure to the neutral error kind."""
    if status_code in _AUTH_STATUS:
        return "authentication"
    if status_code == 429:
        return "rate_limit"
    if status_code in _TRANSIENT_STATUS:
        return "transient"
    if is_context_overflow(message, code=code):
        return "context_overflow"
    if status_code in (400, 413, 422):
        return "invalid_request"
    if exception_name in _TRANSIENT_EXCEPTION_NAMES:
        return "transient"
    if status_code is None and exception_name == "ValueError":
        return "invalid_request"
    return "unknown"


def extract_error_message(exc: BaseException) -> str:
    """Extract a human-readable provider message from an SDK exception."""
    body: object = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str) and message.strip():
                return message.strip()
        for key in ("message", "Message"):
            message = body.get(key)
            if isinstance(message, str) and message.strip():
                return message.strip()
    response: object = getattr(exc, "response", None)
    if isinstance(response, dict):
        error = response.get("Error")
        if isinstance(error, dict):
            message = error.get("Message")
            if isinstance(message, str) and message.strip():
                return message.strip()
    for attr in ("message", "detail"):
        value = getattr(exc, attr, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    text = str(exc).strip()
    return text or type(exc).__name__


def error_code_from_exception(exc: BaseException) -> str | None:
    body: object = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            for key in ("code", "type"):
                code = error.get(key)
                if isinstance(code, str) and code:
                    return code
        code = body.get("code")
        if isinstance(code, str) and code:
            return code
    code = getattr(exc, "code", None)
    return code if isinstance(code, str) else None


def status_code_of(exc: BaseException) -> int | None:
    """Best-effort HTTP status extraction across provider SDK exception shapes."""
    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    response: object = getattr(exc, "response", None)
    if isinstance(response, dict):
        metadata = response.get("ResponseMetadata")
        if isinstance(metadata, dict):
            status = metadata.get("HTTPStatusCode")
            if isinstance(status, int):
                return status
        status = response.get("status")
        if isinstance(status, int):
            return status
    return None


def failed_from_exception(exc: BaseException, *, status_code: int | None = None) -> ModelFailed:
    message = extract_error_message(exc)
    kind = classify_failure(
        status_code=status_code if status_code is not None else status_code_of(exc),
        message=message,
        code=error_code_from_exception(exc),
        exception_name=type(exc).__name__,
    )
    return ModelFailed(message=message, kind=kind)


__all__ = [
    "classify_failure",
    "error_code_from_exception",
    "extract_error_message",
    "failed_from_exception",
    "is_context_overflow",
    "status_code_of",
]
