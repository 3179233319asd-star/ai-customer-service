from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message


class MessageRepository:
    """Database access boundary for conversation messages."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        session_id: int,
        user_id: int | None,
        role: str,
        content: str,
        content_hash: str | None = None,
        model_name: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        finish_reason: str | None = None,
        citations: list[dict[str, object]] | None = None,
        retrieval_snapshot: dict[str, object] | None = None,
        metadata_json: dict[str, object] | None = None,
    ) -> Message:
        """Create and persist a message."""

        message = Message(
            session_id=session_id,
            user_id=user_id,
            role=role,
            content=content,
            content_hash=content_hash,
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            finish_reason=finish_reason,
            citations=citations,
            retrieval_snapshot=retrieval_snapshot,
            metadata_json=metadata_json,
        )
        self.session.add(message)
        await self.session.flush()
        await self.session.refresh(message)
        return message

    async def list_by_session(
        self,
        *,
        session_id: int,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Message]:
        """Return messages in stable chronological order for a session."""

        result = await self.session.execute(
            select(Message)
            .where(Message.session_id == session_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_by_session(self, *, session_id: int) -> int:
        """Return the number of messages in a session."""

        result = await self.session.execute(
            select(func.count(Message.id)).where(Message.session_id == session_id)
        )
        return int(result.scalar_one())

    async def count_by_sessions(self, *, session_ids: Iterable[int]) -> dict[int, int]:
        """Return message counts keyed by session id."""

        ids = list(session_ids)
        if not ids:
            return {}

        result = await self.session.execute(
            select(Message.session_id, func.count(Message.id))
            .where(Message.session_id.in_(ids))
            .group_by(Message.session_id)
        )
        return {int(session_id): int(count) for session_id, count in result.all()}

    async def get_created_at(self, message: Message) -> datetime:
        """Return the creation timestamp, refreshing if the database filled it."""

        if message.created_at is None:
            await self.session.refresh(message)
        return message.created_at
