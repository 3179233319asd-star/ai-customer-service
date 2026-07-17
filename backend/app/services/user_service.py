from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import (
    AuthenticationRequired,
    InvalidCredentials,
    ServiceUnavailable,
    UserAlreadyExists,
    UserNotActive,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.models.daily_usage import DailyUsage
from app.models.user import User
from app.repositories.daily_usage_repository import DailyUsageRepository
from app.repositories.user_repository import UserRepository


@dataclass(frozen=True)
class AuthResult:
    """Authenticated user and issued token metadata."""

    user: User
    access_token: str
    expires_in: int


class UserService:
    """Application service for user registration, authentication, and profile."""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.users = UserRepository(session)
        self.daily_usage = DailyUsageRepository(session)

    async def register_user(
        self,
        *,
        email: str,
        password: str,
        full_name: str | None,
    ) -> AuthResult:
        """Register a customer account and issue an access token."""

        normalized_email = email.lower()
        existing_user = await self.users.get_by_email(normalized_email)
        if existing_user:
            raise UserAlreadyExists()

        now = datetime.now(tz=UTC).replace(tzinfo=None)
        try:
            user = await self.users.create(
                email=normalized_email,
                password_hash=hash_password(password),
                full_name=full_name,
                password_updated_at=now,
            )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise UserAlreadyExists() from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to register user.") from exc

        access_token, expires_in = self._issue_access_token(user)
        return AuthResult(user=user, access_token=access_token, expires_in=expires_in)

    async def authenticate_user(self, *, email: str, password: str) -> AuthResult:
        """Authenticate a user with email and password."""

        try:
            user = await self.users.get_by_email(email.lower())
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to authenticate user.") from exc

        if not user or not verify_password(password, user.password_hash):
            raise InvalidCredentials()
        if not user.is_active:
            raise UserNotActive()

        now = datetime.now(tz=UTC).replace(tzinfo=None)
        try:
            user = await self.users.update_last_login(user, now)
            await self.session.commit()
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to update login metadata.") from exc

        access_token, expires_in = self._issue_access_token(user)
        return AuthResult(user=user, access_token=access_token, expires_in=expires_in)

    async def get_active_user_by_uuid(self, user_uuid: str) -> User:
        """Return the active user identified by a JWT subject."""

        try:
            user = await self.users.get_by_uuid(user_uuid)
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to load current user.") from exc

        if not user:
            raise AuthenticationRequired("Authenticated user does not exist.")
        if not user.is_active:
            raise UserNotActive()
        return user

    async def get_usage_for_date(
        self,
        *,
        user: User,
        usage_date: date,
    ) -> DailyUsage | None:
        """Return persisted daily usage counters for a user."""

        try:
            return await self.daily_usage.get_by_user_and_date(
                user_id=user.id,
                usage_date=usage_date,
            )
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to load daily usage.") from exc

    def _issue_access_token(self, user: User) -> tuple[str, int]:
        """Issue a JWT for a user."""

        return create_access_token(
            subject=user.uuid,
            settings=self.settings,
            additional_claims={"role": user.role},
        )
