from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models.message import Message
from app.models.session import ConversationSession
from app.models.user import User


class AdminSessionOwner(BaseModel):
    """Session owner info returned in admin list views."""

    uuid: str
    email: str
    full_name: str | None

    @classmethod
    def from_user(cls, user: User) -> "AdminSessionOwner":
        """Build from ORM user."""

        return cls(
            uuid=user.uuid,
            email=user.email,
            full_name=user.full_name,
        )


class AdminSessionSummary(BaseModel):
    """Session summary for admin audit list."""

    uuid: str
    title: str | None
    channel: str
    status: str
    message_count: int
    feedback_count: int
    average_rating: float | None
    helpful_count: int
    not_helpful_count: int
    owner: AdminSessionOwner
    last_message_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_session(
        cls,
        conversation: ConversationSession,
        user: User,
        message_count: int,
        *,
        feedback_count: int = 0,
        average_rating: float | None = None,
        helpful_count: int = 0,
        not_helpful_count: int = 0,
    ) -> "AdminSessionSummary":
        """Build from ORM session and owner."""

        return cls(
            uuid=conversation.uuid,
            title=conversation.title,
            channel=conversation.channel,
            status=conversation.status,
            message_count=message_count,
            feedback_count=feedback_count,
            average_rating=average_rating,
            helpful_count=helpful_count,
            not_helpful_count=not_helpful_count,
            owner=AdminSessionOwner.from_user(user),
            last_message_at=conversation.last_message_at,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
        )


class AdminMessageResponse(BaseModel):
    """Message returned in admin session detail."""

    uuid: str
    role: str
    content: str
    user_email: str | None
    model_name: str | None
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str | None
    created_at: datetime

    @classmethod
    def from_message(
        cls,
        message: Message,
        user_email: str | None,
    ) -> "AdminMessageResponse":
        """Build from ORM message with optional user email."""

        return cls(
            uuid=message.uuid,
            role=message.role,
            content=message.content,
            user_email=user_email,
            model_name=message.model_name,
            prompt_tokens=message.prompt_tokens,
            completion_tokens=message.completion_tokens,
            finish_reason=message.finish_reason,
            created_at=message.created_at,
        )


class AdminSessionListPayload(BaseModel):
    """Paginated admin session list response."""

    sessions: list[AdminSessionSummary]
    total: int
    limit: int
    offset: int


class AdminSessionDetailPayload(BaseModel):
    """Admin session detail including messages."""

    session: AdminSessionSummary
    messages: list[AdminMessageResponse]


class AdminFeedbackStatsResponse(BaseModel):
    """Aggregate feedback statistics for admin dashboard."""

    total: int
    average_rating: float | None
    rating_distribution: dict[str, int]
    category_counts: dict[str, int]


class AdminUsageStatsResponse(BaseModel):
    """Aggregate daily usage metrics for admin dashboard."""

    unique_users: int
    message_count: int
    assistant_message_count: int
    upload_count: int
    retrieval_count: int
    prompt_tokens: int
    completion_tokens: int
    embedding_tokens: int
    llm_request_count: int
    llm_error_count: int


class AdminDailyUsagePoint(BaseModel):
    """One day of usage data for chart rendering."""

    usage_date: str
    message_count: int
    assistant_message_count: int
    llm_request_count: int
    llm_error_count: int
    unique_users: int


class AdminDailyUsageResponse(BaseModel):
    """Daily usage breakdown for the admin dashboard chart."""

    daily: list[AdminDailyUsagePoint]
