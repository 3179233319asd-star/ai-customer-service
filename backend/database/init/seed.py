"""Seed initial data: admin user and optional demo knowledge.

Usage:
    cd backend
    python -m database.init.seed
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy import text

from app.core.config import get_settings
from app.core.security import hash_password


ADMIN_EMAIL = "123@qq.com"
ADMIN_PASSWORD = "12345678"
ADMIN_NAME = "管理员"


async def seed_admin(engine) -> None:
    """Create admin user if not exists."""
    settings = get_settings()
    async with AsyncSession(engine) as session:
        result = await session.execute(
            text("SELECT id FROM users WHERE email = :email"),
            {"email": ADMIN_EMAIL},
        )
        existing = result.scalar()
        if existing:
            print(f"[seed] Admin user {ADMIN_EMAIL} already exists, skipping.")
            return

        now = datetime.now(tz=timezone.utc).replace(tzinfo=None)
        password_hash = hash_password(ADMIN_PASSWORD)
        await session.execute(
            text(
                "INSERT INTO users (uuid, email, password_hash, full_name, role, "
                "status, password_updated_at, created_at, updated_at) "
                "VALUES (:uuid, :email, :password_hash, :full_name, 'admin', "
                "'active', :now, :now, :now)"
            ),
            {
                "uuid": str(uuid.uuid4()),
                "email": ADMIN_EMAIL,
                "password_hash": password_hash,
                "full_name": ADMIN_NAME,
                "now": now,
            },
        )
        await session.commit()
        print(f"[seed] Admin user {ADMIN_EMAIL} created successfully.")


async def main() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)
    try:
        await seed_admin(engine)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
