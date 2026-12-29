"""Event data service for CRUD operations on project events.

This service manages Event entities in project-scoped SQLite databases.
The model is shared with the frontend event components.

Uses sync SQLAlchemy sessions with asyncio.to_thread() wrappers to provide
async interface while avoiding issues with SQLite and async operations.
"""

import asyncio
from collections.abc import Sequence
from uuid import UUID, uuid4

from sqlalchemy import select

from kontext.data.models import Event
from kontext.schema import ChannelType, EventType

from .base_service import ProjectDataService


class EventDataService(ProjectDataService):
    """Service for managing Event entities in project databases.

    This service provides CRUD operations for project-scoped events stored
    in SQLite databases. The Event model is shared with the frontend event
    components.

    Uses sync SQLAlchemy Session internally with asyncio.to_thread() wrappers
    to provide async interface while maintaining compatibility with SQLite.
    """

    def _create_event_sync(
        self,
        *,
        event_type: EventType,
        title: str | None = None,
        content: str | None = None,
        user_id: UUID | None = None,
        project_id: UUID | None = None,
        content_id: UUID | None = None,
        channel_type: ChannelType = ChannelType.API,
        ip_address: str | None = None,
        user_agent: str | None = None,
        path: str | None = None,
    ) -> Event:
        """Sync implementation: Create a new event."""
        with self._session_scope() as session:
            event = Event(
                id=uuid4(),
                type=event_type.value,
                title=title,
                content=content,
                user_id=user_id,
                project_id=project_id,
                content_id=content_id,
                channel_type=channel_type.value,
                ip_address=ip_address,
                user_agent=user_agent,
                path=path,
                is_processed=False,
            )

            session.add(event)
            session.flush()

            return self._make_detached(session, event)

    async def create_event_async(
        self,
        *,
        event_type: EventType,
        title: str | None = None,
        content: str | None = None,
        user_id: UUID | None = None,
        project_id: UUID | None = None,
        content_id: UUID | None = None,
        channel_type: ChannelType = ChannelType.API,
        ip_address: str | None = None,
        user_agent: str | None = None,
        path: str | None = None,
    ) -> Event:
        """Create a new event.

        Uses asyncio.to_thread() to run sync database operations.

        Args:
            event_type: The type of event (EventType enum).
            title: Optional human-readable title for the event.
            content: Optional content/description of the event.
            user_id: Optional user ID who triggered the event.
            project_id: Optional project ID the event is associated with.
            content_id: Optional content ID the event relates to.
            channel_type: The channel type (default: ChannelType.API).
            ip_address: Optional IP address of the request.
            user_agent: Optional user agent string.
            path: Optional request path.

        Returns:
            The created Event entity.
        """
        return await asyncio.to_thread(
            self._create_event_sync,
            event_type=event_type,
            title=title,
            content=content,
            user_id=user_id,
            project_id=project_id,
            content_id=content_id,
            channel_type=channel_type,
            ip_address=ip_address,
            user_agent=user_agent,
            path=path,
        )

    def _get_events_by_type_sync(
        self, event_type: str, limit: int = 100, include_processed: bool = False
    ) -> Sequence[Event]:
        """Sync implementation: Get events by type."""
        with self._session_scope(commit=False) as session:
            stmt = select(Event).where(
                Event.type == event_type, Event.project_id == self.project_uuid
            )

            if not include_processed:
                stmt = stmt.where(Event.is_processed == False)  # noqa: E712

            stmt = stmt.order_by(Event.date_created.desc()).limit(limit)

            result = session.execute(stmt)
            return result.scalars().all()

    async def get_events_by_type_async(
        self, event_type: str, limit: int = 100, include_processed: bool = False
    ) -> Sequence[Event]:
        """Get events by type.

        Uses asyncio.to_thread() to run sync database operations.

        Args:
            event_type: The event type to filter by.
            limit: Maximum number of events to return.
            include_processed: Whether to include already processed events.

        Returns:
            List of events matching the type.
        """
        return await asyncio.to_thread(
            self._get_events_by_type_sync, event_type, limit, include_processed
        )
