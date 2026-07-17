from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import Feedback
from app.models.message import Message
from app.models.session import ConversationSession


class FeedbackRepository:
    """Database access boundary for feedback."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_owned_message(
        self,
        *,
        user_id: int,
        message_uuid: str,
    ) -> Message | None:
        """Return a message when its session belongs to the user."""

        result = await self.session.execute(
            select(Message)
            .join(ConversationSession, Message.session_id == ConversationSession.id)
            .where(
                Message.uuid == message_uuid,
                ConversationSession.user_id == user_id,
                ConversationSession.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_duplicate(
        self,
        *,
        user_id: int,
        message_id: int,
        chunk_unique_key: int,
    ) -> Feedback | None:
        """Return duplicate feedback for the same user, message, and target."""

        result = await self.session.execute(
            select(Feedback).where(
                Feedback.user_id == user_id,
                Feedback.message_id == message_id,
                Feedback.chunk_unique_key == chunk_unique_key,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        user_id: int,
        message_id: int,
        rating: int,
        category: str,
        comment: str | None,
        citation_snapshot: dict[str, object] | None,
        chunk_id: int | None = None,
        chunk_unique_key: int | None = None,
    ) -> Feedback:
        """Create and persist feedback."""

        feedback = Feedback(
            user_id=user_id,
            message_id=message_id,
            chunk_id=chunk_id,
            rating=rating,
            category=category,
            comment=comment,
            citation_snapshot=citation_snapshot,
            chunk_unique_key=(
                chunk_unique_key if chunk_unique_key is not None else chunk_id or 0
            ),
        )
        self.session.add(feedback)
        await self.session.flush()
        await self.session.refresh(feedback)
        return feedback
