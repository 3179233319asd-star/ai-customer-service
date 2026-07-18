from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailable, SessionNotFound
from app.models.message import Message
from app.models.session import ConversationSession
from app.models.user import User
from app.repositories.daily_usage_repository import DailyUsageRepository
from app.repositories.feedback_repository import FeedbackRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.session_repository import SessionRepository
from app.schemas.admin import (
    AdminFeedbackStatsResponse,
    AdminSessionDetailPayload,
    AdminSessionListPayload,
    AdminSessionSummary,
    AdminUsageStatsResponse,
    AdminMessageResponse,
)


@dataclass(frozen=True)
class AdminSessionListResult:
    """Admin session list with owners."""

    rows: list[tuple[ConversationSession, User]]
    message_counts: dict[int, int]
    total: int


@dataclass(frozen=True)
class AdminSessionDetailResult:
    """Admin session detail."""

    session: ConversationSession
    owner: User
    messages: list[Message]


class AdminService:
    """Application service for admin analytics and audit."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
    ) -> None:
        self.session = session
        self.settings = settings
        self.sessions = SessionRepository(session)
        self.messages = MessageRepository(session)
        self.feedback = FeedbackRepository(session)
        self.daily_usage = DailyUsageRepository(session)

    async def list_sessions(
        self,
        *,
        limit: int,
        offset: int,
    ) -> AdminSessionListPayload:
        """Return paginated sessions with owner info for admin audit."""

        try:
            rows, total = await self.sessions.list_all(
                limit=limit,
                offset=offset,
            )
            session_ids = [conv.id for conv, _ in rows]
            counts = await self.messages.count_by_sessions(session_ids=session_ids)
            sessions = [
                AdminSessionSummary.from_session(
                    conversation=conv,
                    user=owner,
                    message_count=counts.get(conv.id, 0),
                )
                for conv, owner in rows
            ]
            return AdminSessionListPayload(
                sessions=sessions,
                total=total,
                limit=limit,
                offset=offset,
            )
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to list sessions.") from exc

    async def get_session_detail(
        self,
        *,
        session_uuid: str,
    ) -> AdminSessionDetailPayload:
        """Return one session with messages for admin audit."""

        try:
            row = await self.sessions.get_any_by_uuid(
                session_uuid=session_uuid,
            )
            if row is None:
                raise SessionNotFound()
            conversation, owner = row
            messages = await self.messages.list_by_session(
                session_id=conversation.id,
            )
            message_count = len(messages)
            return AdminSessionDetailPayload(
                session=AdminSessionSummary.from_session(
                    conversation=conversation,
                    user=owner,
                    message_count=message_count,
                ),
                messages=[
                    AdminMessageResponse.from_message(
                        message=msg,
                        user_email=owner.email if msg.user_id == owner.id else None,
                    )
                    for msg in messages
                ],
            )
        except SessionNotFound:
            raise
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to load session detail.") from exc

    async def get_feedback_statistics(self) -> AdminFeedbackStatsResponse:
        """Return aggregate feedback statistics."""

        try:
            stats = await self.feedback.aggregate_stats()
            return AdminFeedbackStatsResponse(
                total=stats["total"],
                average_rating=stats["average_rating"],
                rating_distribution=stats["rating_distribution"],
                category_counts=stats["category_counts"],
            )
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to load feedback statistics.") from exc

    async def get_usage_statistics(
        self,
        *,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> AdminUsageStatsResponse:
        """Return aggregate daily usage metrics."""

        try:
            stats = await self.daily_usage.aggregate_usage(
                from_date=from_date,
                to_date=to_date,
            )
            return AdminUsageStatsResponse(
                unique_users=stats["unique_users"],
                message_count=stats["message_count"],
                assistant_message_count=stats["assistant_message_count"],
                upload_count=stats["upload_count"],
                retrieval_count=stats["retrieval_count"],
                prompt_tokens=stats["prompt_tokens"],
                completion_tokens=stats["completion_tokens"],
                embedding_tokens=stats["embedding_tokens"],
                llm_request_count=stats["llm_request_count"],
                llm_error_count=stats["llm_error_count"],
            )
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to load usage statistics.") from exc
