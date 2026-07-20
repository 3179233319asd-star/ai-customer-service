from __future__ import annotations

from hashlib import sha256

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    FeedbackCitationNotFound,
    MessageNotFound,
    ServiceUnavailable,
)
from app.models.feedback import Feedback
from app.models.message import Message
from app.models.user import User
from app.repositories.feedback_repository import FeedbackRepository


class FeedbackService:
    """Application service for assistant feedback."""

    def __init__(self, *, session: AsyncSession) -> None:
        self.session = session
        self.feedback = FeedbackRepository(session)

    async def create_feedback(
        self,
        *,
        user: User,
        message_uuid: str,
        rating: int,
        category: str,
        comment: str | None,
        citation_id: str | None = None,
    ) -> tuple[Feedback, Message]:
        """Persist feedback for an owned assistant message."""

        try:
            message = await self.feedback.get_owned_message(
                user_id=user.id,
                message_uuid=message_uuid,
            )
            if message is None or message.role != "assistant":
                raise MessageNotFound()

            citation_snapshot = self._citation_snapshot(
                message=message,
                citation_id=citation_id,
            )
            chunk_unique_key = self._feedback_target_key(
                citation_snapshot=citation_snapshot,
            )
            duplicate = await self.feedback.get_duplicate(
                user_id=user.id,
                message_id=message.id,
                chunk_unique_key=chunk_unique_key,
            )
            if duplicate is not None:
                # Allow re-rating: update existing feedback in place
                duplicate.rating = rating
                duplicate.category = category
                duplicate.comment = comment
                duplicate.citation_snapshot = citation_snapshot
                await self.session.flush()
                await self.session.refresh(duplicate)
                await self.session.commit()
                return duplicate, message

            feedback = await self.feedback.create(
                user_id=user.id,
                message_id=message.id,
                rating=rating,
                category=category,
                comment=comment,
                citation_snapshot=citation_snapshot,
                chunk_unique_key=chunk_unique_key,
            )
            await self.session.commit()
            return feedback, message
        except (MessageNotFound, FeedbackCitationNotFound):
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to create feedback.") from exc

    def _citation_snapshot(
        self,
        *,
        message: Message,
        citation_id: str | None,
    ) -> dict[str, object] | None:
        """Return the stored citation matching a public citation id."""

        if citation_id is None:
            return None
        for citation in message.citations or []:
            if str(citation.get("citation_id")) == citation_id:
                return dict(citation)
        raise FeedbackCitationNotFound()

    def _feedback_target_key(
        self,
        *,
        citation_snapshot: dict[str, object] | None,
    ) -> int:
        """Build a stable target key for message-level or citation-level feedback."""

        if citation_snapshot is None:
            return 0
        key_source = str(
            citation_snapshot.get("chunk_uuid")
            or citation_snapshot.get("citation_id")
            or citation_snapshot
        )
        digest = sha256(key_source.encode("utf-8")).hexdigest()
        return int(digest[:12], 16)
