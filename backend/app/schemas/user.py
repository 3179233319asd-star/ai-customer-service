from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.daily_usage import DailyUsage
from app.models.user import User

Password = Annotated[
    str,
    Field(
        min_length=8,
        max_length=128,
        description="Password with at least 8 characters.",
    ),
]


class RegisterRequest(BaseModel):
    """Request body for account registration."""

    email: EmailStr
    password: Password
    full_name: str | None = Field(default=None, max_length=128)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str | None) -> str | None:
        """Trim optional display name and normalize blank input."""

        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class LoginRequest(BaseModel):
    """Request body for password login."""

    email: EmailStr
    password: Password


class UserProfile(BaseModel):
    """User profile returned by authenticated APIs."""

    model_config = ConfigDict(from_attributes=True)

    uuid: str
    email: EmailStr
    full_name: str | None
    role: str
    status: str
    last_login_at: datetime | None
    created_at: datetime

    @classmethod
    def from_user(cls, user: User) -> "UserProfile":
        """Build a public profile from an ORM user."""

        return cls.model_validate(user)


class AuthTokenResponse(BaseModel):
    """Authentication response with JWT and user summary."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfile


class ProfileResponse(BaseModel):
    """Current user profile response payload."""

    user: UserProfile


class LogoutResponse(BaseModel):
    """Logout response for stateless JWT authentication."""

    revoked: bool
    message: str


class DailyUsageResponse(BaseModel):
    """Daily usage counters response payload."""

    usage_date: date
    message_count: int = 0
    assistant_message_count: int = 0
    upload_count: int = 0
    retrieval_count: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    embedding_tokens: int = 0
    llm_request_count: int = 0
    llm_error_count: int = 0

    @classmethod
    def from_usage(
        cls,
        usage: DailyUsage | None,
        usage_date: date,
    ) -> "DailyUsageResponse":
        """Build usage counters, returning zero counters when no row exists."""

        if usage is None:
            return cls(usage_date=usage_date)
        return cls(
            usage_date=usage.usage_date,
            message_count=usage.message_count,
            assistant_message_count=usage.assistant_message_count,
            upload_count=usage.upload_count,
            retrieval_count=usage.retrieval_count,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            embedding_tokens=usage.embedding_tokens,
            llm_request_count=usage.llm_request_count,
            llm_error_count=usage.llm_error_count,
        )


class DailyUsagePayload(BaseModel):
    """Wrapper payload for daily usage endpoint."""

    usage: DailyUsageResponse
