from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import Feedback
from app.models.message import Message
from app.models.session import ConversationSession
from app.models.user import User


class SessionRepository:
    """Database access boundary for conversation sessions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        user_id: int,
        title: str | None,
        channel: str = "web",
        status: str = "active",
    ) -> ConversationSession:
        """Create and persist a conversation session."""

        conversation = ConversationSession(
            user_id=user_id,
            title=title,
            channel=channel,
            status=status,
        )
        self.session.add(conversation)
        await self.session.flush()
        await self.session.refresh(conversation)
        return conversation

    async def get_owned_by_uuid(
        self,
        *,
        user_id: int,
        session_uuid: str,
    ) -> ConversationSession | None:
        """Return a visible session by UUID when it belongs to the user."""

        result = await self.session.execute(
            select(ConversationSession).where(
                ConversationSession.uuid == session_uuid,
                ConversationSession.user_id == user_id,
                ConversationSession.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self,
        *,
        user_id: int,
        limit: int,
        offset: int,
    ) -> tuple[list[ConversationSession], int]:
        """Return visible sessions for a user and the total matching count."""

        total_result = await self.session.execute(
            select(func.count(ConversationSession.id)).where(
                ConversationSession.user_id == user_id,
                ConversationSession.deleted_at.is_(None),
            )
        )
        total = int(total_result.scalar_one())

        sort_timestamp = func.coalesce(
            ConversationSession.last_message_at,
            ConversationSession.created_at,
        )
        result = await self.session.execute(
            select(ConversationSession)
            .where(
                ConversationSession.user_id == user_id,
                ConversationSession.deleted_at.is_(None),
            )
            .order_by(desc(sort_timestamp), desc(ConversationSession.id))
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), total

    async def list_recent_messages(
        self,
        *,
        session_id: int,
        limit: int,
    ) -> list[Message]:
        """Return the most recent messages for a session in chronological order."""

        result = await self.session.execute(
            select(Message)
            .where(Message.session_id == session_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
        messages = list(result.scalars().all())
        return list(reversed(messages))

    async def update_last_message_at(
        self,
        *,
        conversation: ConversationSession,
        last_message_at: datetime,
    ) -> ConversationSession:
        """Persist the latest message timestamp on a session."""

        conversation.last_message_at = last_message_at
        await self.session.flush()
        await self.session.refresh(conversation)
        return conversation

    async def list_all(
        self,
        *,
        limit: int,
        offset: int,
        q: str | None = None,
        status: str | None = None,
        min_rating: int | None = None,
        sort: str = "last_message_at",
        order: str = "desc",
    ) -> tuple[list[tuple[ConversationSession, User]], int]:
        """Return all sessions (including soft-deleted) with joined owner, newest first."""

        message_counts = (
            select(
                Message.session_id.label("session_id"),
                func.count(Message.id).label("message_count"),
            )
            .group_by(Message.session_id)
            .subquery()
        )
        feedback_stats = (
            select(
                Message.session_id.label("session_id"),
                func.avg(Feedback.rating).label("average_rating"),
            )
            .join(Feedback, Feedback.message_id == Message.id)
            .group_by(Message.session_id)
            .subquery()
        )
        conditions = []
        if q and q.strip():
            pattern = f"%{q.strip()}%"
            conditions.append(
                or_(
                    ConversationSession.title.ilike(pattern),
                    User.email.ilike(pattern),
                    User.full_name.ilike(pattern),
                )
            )
        if status:
            conditions.append(ConversationSession.status == status)
        if min_rating is not None:
            conditions.append(feedback_stats.c.average_rating >= min_rating)

        total_result = await self.session.execute(
            select(func.count(ConversationSession.id))
            .join(User, ConversationSession.user_id == User.id)
            .outerjoin(message_counts, message_counts.c.session_id == ConversationSession.id)
            .outerjoin(feedback_stats, feedback_stats.c.session_id == ConversationSession.id)
            .where(*conditions)
        )
        total = int(total_result.scalar_one())

        sort_timestamp = func.coalesce(
            ConversationSession.last_message_at,
            ConversationSession.created_at,
        )
        sort_columns = {
            "last_message_at": sort_timestamp,
            "created_at": ConversationSession.created_at,
            "message_count": func.coalesce(message_counts.c.message_count, 0),
            "average_rating": func.coalesce(feedback_stats.c.average_rating, 0),
        }
        sort_column = sort_columns.get(sort, sort_timestamp)
        direction = asc if order == "asc" else desc
        result = await self.session.execute(
            select(ConversationSession, User)
            .join(User, ConversationSession.user_id == User.id)
            .outerjoin(message_counts, message_counts.c.session_id == ConversationSession.id)
            .outerjoin(feedback_stats, feedback_stats.c.session_id == ConversationSession.id)
            .where(*conditions)
            .order_by(direction(sort_column), desc(ConversationSession.id))
            .limit(limit)
            .offset(offset)
        )
        return list(result.all()), total

    async def get_any_by_uuid(
        self,
        *,
        session_uuid: str,
    ) -> tuple[ConversationSession, User] | None:
        """Return a session (including soft-deleted) with its owner, regardless of user."""

        result = await self.session.execute(
            select(ConversationSession, User)
            .join(User, ConversationSession.user_id == User.id)
            .where(
                ConversationSession.uuid == session_uuid,
            )
        )
        return result.one_or_none()

    async def soft_delete_by_uuid(
        self,
        *,
        session_uuid: str,
        user_id: int,
    ) -> bool:
        """Mark a session as deleted. Returns True if a row was affected."""

        result = await self.session.execute(
            select(ConversationSession).where(
                ConversationSession.uuid == session_uuid,
                ConversationSession.user_id == user_id,
                ConversationSession.deleted_at.is_(None),
            )
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            return False
        conversation.deleted_at = datetime.now(timezone.utc)
        await self.session.flush()
        return True

    async def list_all_for_export(
        self,
        *,
        limit: int = 10_000,
    ) -> list[tuple[ConversationSession, User, Message, Feedback | None]]:
        """Return all sessions (including soft-deleted) with owners, messages and feedback for CSV export."""

        result = await self.session.execute(
            select(ConversationSession, User, Message, Feedback)
            .join(User, ConversationSession.user_id == User.id)
            .join(Message, Message.session_id == ConversationSession.id)
            .outerjoin(Feedback, Feedback.message_id == Message.id)
            .order_by(ConversationSession.id.desc(), Message.created_at.asc(), Feedback.created_at.asc())
            .limit(limit)
        )
        return list(result.all())

    async def update_title(
        self,
        *,
        conversation: ConversationSession,
        title: str,
    ) -> ConversationSession:
        """Update the session title."""

        conversation.title = title
        await self.session.flush()
        await self.session.refresh(conversation)
        return conversation
