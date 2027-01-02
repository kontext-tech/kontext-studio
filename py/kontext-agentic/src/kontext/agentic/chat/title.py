"""Chat session title generation from the first completed reply.

The title call runs on the session's own resolved model client and its usage
is folded into the session's token accounting alongside the turn's usage.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from kontext.common.contracts import (
    ModelFailed,
    ModelMessage,
    ModelRequest,
    ModelUsage,
    TextDelta,
    TextPart,
)
from kontext.schema import (
    ChatSessionTitleSource,
    EventData,
    ModelReasoningEffort,
    RunEvent,
    SessionTitleChangedEventData,
    SimpleRunEvent,
    UpdateChatSessionRequest,
)

from ..core.runtime.usage import call_token_usage

if TYPE_CHECKING:
    from kontext.common.protocols import ChatSessionServiceProtocol, ModelClientProtocol

logger = logging.getLogger(__name__)

TITLE_SYSTEM_PROMPT = (
    "You name chat conversations. Read the first exchange and reply with only a "
    "concise title for the conversation: 3 to 6 words, plain text, no quotes, no "
    "trailing punctuation, and no commentary."
)
TITLE_MAX_TOKENS = 48
TITLE_MAX_LENGTH = 60
TITLE_TRANSCRIPT_LIMIT = 1500

_QUOTE_CHARS = "\"'`\u201c\u201d\u2018\u2019"
_TITLE_PREFIX_RE = re.compile(r"^(?:title|session title)\s*:\s*", re.IGNORECASE)


@dataclass(frozen=True)
class TitleGenerationResult:
    """Outcome of one title model call."""

    title: str | None
    usage: ModelUsage | None


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _truncate(text: str, limit: int) -> str:
    normalized = _normalize_whitespace(text)
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 1].rstrip() + "…"


def build_title_request(user_message: str, assistant_message: str) -> ModelRequest:
    transcript_parts = [f"User: {_truncate(user_message, TITLE_TRANSCRIPT_LIMIT)}"]
    if assistant_message.strip():
        transcript_parts.append(
            f"Assistant: {_truncate(assistant_message, TITLE_TRANSCRIPT_LIMIT)}"
        )
    transcript = "\n\n".join(transcript_parts)
    return ModelRequest(
        system=TITLE_SYSTEM_PROMPT,
        messages=(
            ModelMessage(
                role="user",
                parts=(TextPart(text=f"Name this conversation:\n\n{transcript}"),),
            ),
        ),
        max_tokens=TITLE_MAX_TOKENS,
        reasoning_effort=ModelReasoningEffort.LOW,
    )


def sanitize_title(raw: str) -> str | None:
    """Reduce a model reply to one clean, bounded title line."""
    title = ""
    for candidate in raw.splitlines():
        candidate = _normalize_whitespace(candidate).strip("*_`").strip()
        candidate = _TITLE_PREFIX_RE.sub("", candidate).strip()
        candidate = candidate.strip(_QUOTE_CHARS).strip()
        if candidate:
            title = candidate
            break
    if not title:
        return None
    title = title.rstrip(".!?:;,\uff0c\u3002 ")
    if not title:
        return None
    if len(title) > TITLE_MAX_LENGTH:
        title = title[: TITLE_MAX_LENGTH - 1].rstrip() + "…"
    return title


async def generate_session_title(
    *,
    model_client: ModelClientProtocol,
    user_message: str,
    assistant_message: str,
) -> TitleGenerationResult:
    """Ask the session's model for a title. Never raises on model failures."""
    request = build_title_request(user_message, assistant_message)
    text_parts: list[str] = []
    usage: ModelUsage | None = None
    try:
        async for model_event in model_client.stream(request):
            if isinstance(model_event, TextDelta):
                text_parts.append(model_event.text)
            elif isinstance(model_event, ModelUsage):
                usage = model_event
            elif isinstance(model_event, ModelFailed):
                logger.warning("Session title generation failed: %s", model_event.message)
                return TitleGenerationResult(title=None, usage=usage)
    except Exception as exc:
        logger.warning("Session title generation failed: %s", exc)
        return TitleGenerationResult(title=None, usage=usage)
    return TitleGenerationResult(title=sanitize_title("".join(text_parts)), usage=usage)


async def apply_generated_session_title(
    *,
    model_client: ModelClientProtocol,
    chat_session_service: ChatSessionServiceProtocol,
    session_id: str,
    user_id: str | None,
    user_message: str,
    assistant_message: str,
) -> tuple[SimpleRunEvent | None, ModelUsage | None]:
    """Generate and persist a title for a still-seeded session.

    Returns the stream event announcing the new title and the title call's
    usage. Model failures leave the seed title in place.
    """
    if not user_message.strip() and not assistant_message.strip():
        return None, None

    session = await chat_session_service.get_session(session_id)
    if session is None or session.title_source != ChatSessionTitleSource.SEED:
        return None, None

    result = await generate_session_title(
        model_client=model_client,
        user_message=user_message,
        assistant_message=assistant_message,
    )
    if result.title is None:
        return None, result.usage

    # Re-read before writing: a manual rename can land while the model runs.
    try:
        current = await chat_session_service.get_session(session_id)
        if current is None or current.title_source != ChatSessionTitleSource.SEED:
            return None, result.usage

        await chat_session_service.update_session(
            session_id,
            UpdateChatSessionRequest(
                session_name=result.title,
                title_source=ChatSessionTitleSource.AUTO,
            ),
            user_id,
        )
    except Exception as exc:
        # The model call already spent tokens: keep its usage countable even
        # when the title could not be persisted.
        logger.warning("Failed to persist generated session title: %s", exc)
        return None, result.usage
    usage_payload = call_token_usage(result.usage) if result.usage else None
    event = SimpleRunEvent(
        event_type=RunEvent.SESSIONTITLECHANGED,
        event_data=EventData(
            root=SessionTitleChangedEventData(title=result.title, usage=usage_payload)
        ),
    )
    return event, result.usage
