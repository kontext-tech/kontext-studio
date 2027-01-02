"""Model-client port implemented by provider clients in ``kontext-llm``."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from ..contracts.model_messages import ModelRequest, ModelStreamEvent


class ModelClientProtocol(Protocol):
    """Streams one model response for a neutral request.

    Implementations translate the neutral request into their provider wire
    shape, stream normalized events, and report provider failures as a final
    ``ModelFailed`` event instead of raising. Retries and timeouts are
    client-owned and apply only to the model call.
    """

    def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]: ...
