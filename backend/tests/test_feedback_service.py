from __future__ import annotations

import asyncio

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.models import Base
from app.repositories.message_repository import MessageRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.feedback_service import FeedbackService


def test_feedback_service_stores_citation_snapshot() -> None:
    async def run() -> dict[str, object]:
        engine = create_async_engine(
            "sqlite+aiosqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        try:
            async with factory() as session:
                user = await UserRepository(session).create(
                    email="feedback-service@example.com",
                    password_hash="bcrypt_sha256$test",
                    full_name="Feedback Service Tester",
                )
                conversation = await SessionRepository(session).create(
                    user_id=user.id,
                    title="Citation feedback",
                )
                message = await MessageRepository(session).create(
                    session_id=conversation.id,
                    user_id=None,
                    role="assistant",
                    content="Refunds are available. [C1]",
                    citations=[
                        {
                            "citation_id": "C1",
                            "chunk_uuid": "chunk-uuid",
                            "original_filename": "refund-policy.txt",
                            "score": 0.93,
                        }
                    ],
                )
                await session.commit()

                feedback, _ = await FeedbackService(session=session).create_feedback(
                    user=user,
                    message_uuid=message.uuid,
                    rating=2,
                    category="missing_citation",
                    comment=None,
                    citation_id="C1",
                )
                return feedback.citation_snapshot or {}
        finally:
            await engine.dispose()

    snapshot = asyncio.run(run())

    assert snapshot["citation_id"] == "C1"
    assert snapshot["chunk_uuid"] == "chunk-uuid"
    assert snapshot["original_filename"] == "refund-policy.txt"
