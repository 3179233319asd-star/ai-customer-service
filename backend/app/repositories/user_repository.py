from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    """Database access boundary for users."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        """Return a user by normalized email address."""

        result = await self.session.execute(
            select(User).where(func.lower(User.email) == email.lower())
        )
        return result.scalar_one_or_none()

    async def get_by_uuid(self, user_uuid: str) -> User | None:
        """Return a user by public UUID."""

        result = await self.session.execute(select(User).where(User.uuid == user_uuid))
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        email: str,
        password_hash: str,
        full_name: str | None,
        role: str = "customer",
        status: str = "active",
        password_updated_at: datetime | None = None,
    ) -> User:
        """Create and persist a user."""

        user = User(
            email=email.lower(),
            password_hash=password_hash,
            full_name=full_name,
            role=role,
            status=status,
            password_updated_at=password_updated_at,
        )
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def update_last_login(self, user: User, logged_in_at: datetime) -> User:
        """Persist the user's last successful login timestamp."""

        user.last_login_at = logged_in_at
        await self.session.flush()
        await self.session.refresh(user)
        return user
