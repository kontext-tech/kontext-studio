"""
Chat session token usage data service for accurate time-series tracking.

This service manages token consumption records with proper temporal attribution,
ensuring daily and monthly aggregations reflect when tokens were actually consumed
rather than when the session was created.
"""

import asyncio
import logging
from datetime import datetime
from uuid import UUID

from kontext.common.utils.datetime_utils import utc_now

from .base_service import ProjectDataService, ensure_uuid
from .models import ChatSessionTokenUsage

logger = logging.getLogger(__name__)


class ChatSessionTokenUsageDataService(ProjectDataService):
    """Service for managing time-series token usage records.

    This service tracks token consumption per chat turn with accurate timestamps,
    enabling correct daily and monthly aggregation regardless of session creation date.
    """

    # =========================================================================
    # Async Interface (for FastAPI endpoints)
    # =========================================================================

    async def record_token_usage_delta_async(
        self,
        *,
        chat_session_id: UUID | str,
        project_id: UUID | str,
        previous_inbound: int,
        previous_outbound: int,
        current_inbound: int,
        current_outbound: int,
        model_selection_id: str | None = None,
        job_run_id: UUID | str | None = None,
        consumed_at: datetime | None = None,
    ) -> None:
        """Record token usage as delta from previous cumulative values.

        This method calculates the delta between current cumulative totals and
        previous totals, storing only the incremental usage for this turn.

        Args:
            chat_session_id: The chat session ID
            project_id: The project ID
            previous_inbound: Previous cumulative inbound tokens
            previous_outbound: Previous cumulative outbound tokens
            current_inbound: New cumulative inbound tokens
            current_outbound: New cumulative outbound tokens
            model_selection_id: Optional model selection ID for aggregation
            job_run_id: Optional job run ID for tracking
            consumed_at: When tokens were consumed (defaults to now)
        """
        return await asyncio.to_thread(
            self._record_token_usage_delta_sync,
            chat_session_id=chat_session_id,
            project_id=project_id,
            previous_inbound=previous_inbound,
            previous_outbound=previous_outbound,
            current_inbound=current_inbound,
            current_outbound=current_outbound,
            model_selection_id=model_selection_id,
            job_run_id=job_run_id,
            consumed_at=consumed_at,
        )

    # =========================================================================
    # Sync Implementation
    # =========================================================================

    def _record_token_usage_delta_sync(
        self,
        *,
        chat_session_id: UUID | str,
        project_id: UUID | str,
        previous_inbound: int,
        previous_outbound: int,
        current_inbound: int,
        current_outbound: int,
        model_selection_id: str | None = None,
        job_run_id: UUID | str | None = None,
        consumed_at: datetime | None = None,
    ) -> None:
        """Record token usage delta (sync implementation).

        Calculates the difference between current and previous cumulative totals
        and stores as an incremental record.
        """
        # Calculate delta
        delta_inbound = current_inbound - previous_inbound
        delta_outbound = current_outbound - previous_outbound

        # Validate deltas - negative values indicate counter reset or inconsistency
        if delta_inbound < 0 or delta_outbound < 0:
            logger.warning(
                "Token usage counter regression detected for session %s: "
                "previous=(%d, %d), current=(%d, %d), delta=(%d, %d). "
                "This may indicate a counter reset or inconsistent state. Skipping recording.",
                chat_session_id,
                previous_inbound,
                previous_outbound,
                current_inbound,
                current_outbound,
                delta_inbound,
                delta_outbound,
            )
            return

        # Only record if there's actual token usage (both zero means no change)
        if delta_inbound == 0 and delta_outbound == 0:
            logger.debug(
                "No token usage delta to record for session %s",
                chat_session_id,
            )
            return

        if consumed_at is None:
            consumed_at = utc_now()

        with self._session_scope() as session:
            record = ChatSessionTokenUsage(
                chat_session_id=ensure_uuid(chat_session_id),
                project_id=ensure_uuid(project_id),
                job_run_id=ensure_uuid(job_run_id) if job_run_id else None,
                model_selection_id=model_selection_id,
                tokens_inbound=delta_inbound,
                tokens_outbound=delta_outbound,
                consumed_at=consumed_at,
            )
            session.add(record)
            session.flush()

            logger.debug(
                "Recorded token usage for session %s: +%d inbound, +%d outbound at %s",
                chat_session_id,
                delta_inbound,
                delta_outbound,
                consumed_at,
            )
