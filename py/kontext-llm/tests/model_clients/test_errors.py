from __future__ import annotations

from types import SimpleNamespace

from kontext.llm.model_clients.errors import (
    classify_failure,
    extract_error_message,
    failed_from_exception,
    is_context_overflow,
    status_code_of,
)


class _StatusError(Exception):
    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def test_classify_failure_status_mapping() -> None:
    assert classify_failure(status_code=401, message="no") == "authentication"
    assert classify_failure(status_code=403, message="no") == "authentication"
    assert classify_failure(status_code=429, message="slow") == "rate_limit"
    assert classify_failure(status_code=503, message="down") == "transient"
    assert classify_failure(status_code=400, message="bad input") == "invalid_request"
    assert classify_failure(exception_name="TimeoutError") == "transient"
    assert classify_failure(exception_name="ValueError", message="bad config") == "invalid_request"
    assert classify_failure(message="something odd") == "unknown"


def test_classify_failure_detects_context_overflow() -> None:
    assert is_context_overflow("This model's maximum context length is 128000 tokens")
    assert is_context_overflow("prompt is too long: 210000 tokens")
    assert is_context_overflow("", code="context_length_exceeded")

    assert classify_failure(status_code=400, message="maximum context length exceeded") == (
        "context_overflow"
    )
    assert (
        classify_failure(
            status_code=400,
            message="bad request",
            code="context_length_exceeded",
        )
        == "context_overflow"
    )


def test_extract_error_message_handles_provider_body_shapes() -> None:
    openai_like = SimpleNamespace(
        body={"error": {"message": "Invalid API key", "code": "invalid_api_key"}},
        message="Invalid API key",
    )
    assert extract_error_message(openai_like) == "Invalid API key"  # type: ignore[arg-type]

    body_message = SimpleNamespace(body={"message": "  quota exceeded  "})
    assert extract_error_message(body_message) == "quota exceeded"  # type: ignore[arg-type]

    assert extract_error_message(RuntimeError("plain failure")) == "plain failure"


def test_status_code_extraction_shapes() -> None:
    assert status_code_of(_StatusError("x", 429)) == 429

    boto_like = SimpleNamespace(
        response={"ResponseMetadata": {"HTTPStatusCode": 502}, "Error": {"Message": "oops"}}
    )
    assert status_code_of(boto_like) == 502  # type: ignore[arg-type]

    google_like = SimpleNamespace(code=400, message="bad request")
    assert status_code_of(google_like) == 400  # type: ignore[arg-type]


def test_failed_from_exception_maps_rate_limit() -> None:
    failed = failed_from_exception(_StatusError("Too many requests", 429))

    assert failed.kind == "rate_limit"
    assert failed.message == "Too many requests"
