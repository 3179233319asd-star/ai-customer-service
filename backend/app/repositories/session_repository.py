from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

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
    ) -> tuple[list[tuple[ConversationSession, User]], int]:
        """Return all non-deleted sessions with joined owner, newest first."""

        total_result = await self.session.execute(
            select(func.count(ConversationSession.id)).where(
                ConversationSession.deleted_at.is_(None),
            )
        )
        total = int(total_result.scalar_one())

        sort_timestamp = func.coalesce(
            ConversationSession.last_message_at,
            ConversationSession.created_at,
        )
        result = await self.session.execute(
            select(ConversationSession, User)
            .join(User, ConversationSession.user_id == User.id)
            .where(ConversationSession.deleted_at.is_(None))
            .order_by(desc(sort_timestamp), desc(ConversationSession.id))
            .limit(limit)
            .offset(offset)
        )
        return list(result.all()), total

    async def get_any_by_uuid(
        self,
        *,
        session_uuid: str,
    ) -> tuple[ConversationSession, User] | None:
        """Return a non-deleted session with its owner, regardless of user."""

        result = await self.session.execute(
            select(ConversationSession, User)
            .join(User, ConversationSession.user_id == User.id)
            .where(
                ConversationSession.uuid == session_uuid,
                ConversationSession.deleted_at.is_(None),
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
