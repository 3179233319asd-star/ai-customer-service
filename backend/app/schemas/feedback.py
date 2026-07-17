from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.feedback import Feedback
from app.models.message import Message


FeedbackCategory = Literal[
    "helpful",
    "not_helpful",
    "incorrect",
    "unsafe",
    "missing_citation",
    "other",
]


class CreateFeedbackRequest(BaseModel):
    """Request body for assistant message feedback."""

    rating: int = Field(ge=1, le=5)
    category: FeedbackCategory
    comment: str | None = Field(default=None, max_length=2000)
    citation_id: str | None = Field(default=None, max_length=32)

    @field_validator("comment", "citation_id")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        """Trim optional strings and normalize blanks."""

        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class FeedbackResponse(BaseModel):
    """Public feedback payload."""

    uuid: str
    message_uuid: str
    rating: int
    category: str
    comment: str | None
    citation_id: str | None
    citation_snapshot: dict[str, object] | None
    created_at: datetime

    @classmethod
    def from_feedback(
        cls,
        *,
        feedback: Feedback,
        message: Message,
    ) -> "FeedbackResponse":
        """Build a public feedback response."""

        citation_id = None
        if feedback.citation_snapshot:
            raw_citation_id = feedback.citation_snapshot.get("citation_id")
            citation_id = str(raw_citation_id) if raw_citation_id is not None else None
        return cls(
            uuid=feedback.uuid,
            message_uuid=message.uuid,
            rating=feedback.rating,
            category=feedback.category,
            comment=feedback.comment,
            citation_id=citation_id,
            citation_snapshot=feedback.citation_snapshot,
            created_at=feedback.created_at,
        )


class FeedbackPayload(BaseModel):
    """Wrapper payload for created feedback."""

    feedback: FeedbackResponse
