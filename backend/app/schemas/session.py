from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.message import Message
from app.models.session import ConversationSession


class CreateSessionRequest(BaseModel):
    """Request body for creating a conversation session."""

    title: str | None = Field(default=None, max_length=255)
    channel: Literal["web", "api", "admin", "integration"] = "web"

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        """Trim optional title and normalize blank input."""

        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class AppendMessageRequest(BaseModel):
    """Request body for appending a user-authored message."""

    role: Literal["user"]
    content: str = Field(min_length=1, max_length=20000)

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        """Trim message content while rejecting blank messages."""

        normalized = value.strip()
        if not normalized:
            raise ValueError("Message content must not be blank.")
        return normalized


class ChatRequest(BaseModel):
    """Request body for creating a chat turn."""

    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        """Trim chat content while rejecting blank messages."""

        normalized = value.strip()
        if not normalized:
            raise ValueError("Chat content must not be blank.")
        return normalized


class SessionSummary(BaseModel):
    """Conversation session summary returned by list and detail APIs."""

    uuid: str
    title: str | None
    channel: str
    status: str
    message_count: int
    last_message_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_session(
        cls,
        conversation: ConversationSession,
        message_count: int,
    ) -> "SessionSummary":
        """Build a public session summary from an ORM session."""

        return cls(
            uuid=conversation.uuid,
            title=conversation.title,
            channel=conversation.channel,
            status=conversation.status,
            message_count=message_count,
            last_message_at=conversation.last_message_at,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
        )


class MessageResponse(BaseModel):
    """Persisted message returned by conversation APIs."""

    uuid: str
    role: str
    content: str
    user_uuid: str | None
    parent_message_uuid: str | None = None
    model_name: str | None
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int | None
    finish_reason: str | None
    citations: list[dict[str, object]] | None
    metadata_json: dict[str, object] | None = Field(default=None, alias="metadata")
    created_at: datetime

    @classmethod
    def from_message(
        cls,
        message: Message,
        user_uuid: str | None,
        parent_message_uuid: str | None = None,
    ) -> "MessageResponse":
        """Build a public message payload from an ORM message."""

        return cls(
            uuid=message.uuid,
            role=message.role,
            content=message.content,
            user_uuid=user_uuid,
            parent_message_uuid=parent_message_uuid,
            model_name=message.model_name,
            prompt_tokens=message.prompt_tokens,
            completion_tokens=message.completion_tokens,
            latency_ms=message.latency_ms,
            finish_reason=message.finish_reason,
            citations=message.citations,
            metadata_json=message.metadata_json,
            created_at=message.created_at,
        )


class SessionPayload(BaseModel):
    """Wrapper payload for a single session."""

    session: SessionSummary


class SessionListPayload(BaseModel):
    """Paginated session list response payload."""

    sessions: list[SessionSummary]
    total: int
    limit: int
    offset: int


class SessionDetailPayload(BaseModel):
    """Session detail response payload including messages."""

    session: SessionSummary
    messages: list[MessageResponse]


class MessagePayload(BaseModel):
    """Wrapper payload for a single message."""

    message: MessageResponse


class ChatTurnResponse(BaseModel):
    """Persisted messages created for one non-streaming chat turn."""

    user_message: MessageResponse
    assistant_message: MessageResponse


class ChatTurnPayload(BaseModel):
    """Wrapper payload for a created chat turn."""

    turn: ChatTurnResponse
