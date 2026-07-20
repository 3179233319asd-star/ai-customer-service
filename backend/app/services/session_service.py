from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ServiceUnavailable, SessionNotFound
from app.models.message import Message
from app.models.session import ConversationSession
from app.models.user import User
from app.repositories.message_repository import MessageRepository
from app.repositories.session_repository import SessionRepository


@dataclass(frozen=True)
class SessionListResult:
    """Paginated sessions and message counts."""

    sessions: list[ConversationSession]
    message_counts: dict[int, int]
    total: int


@dataclass(frozen=True)
class SessionDetailResult:
    """Session detail data loaded for the current user."""

    session: ConversationSession
    messages: list[Message]
    message_count: int


class SessionService:
    """Application service for conversation session management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.sessions = SessionRepository(session)
        self.messages = MessageRepository(session)

    async def create_session(
        self,
        *,
        user: User,
        title: str | None,
        channel: str,
    ) -> ConversationSession:
        """Create a conversation session for the authenticated user."""

        try:
            conversation = await self.sessions.create(
                user_id=user.id,
                title=title,
                channel=channel,
            )
            await self.session.commit()
            return conversation
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to create session.") from exc

    async def list_sessions(
        self,
        *,
        user: User,
        limit: int,
        offset: int,
    ) -> SessionListResult:
        """Return visible conversation sessions for a user."""

        try:
            sessions, total = await self.sessions.list_by_user(
                user_id=user.id,
                limit=limit,
                offset=offset,
            )
            counts = await self.messages.count_by_sessions(
                session_ids=[conversation.id for conversation in sessions],
            )
            return SessionListResult(
                sessions=sessions,
                message_counts=counts,
                total=total,
            )
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to list sessions.") from exc

    async def get_session_detail(
        self,
        *,
        user: User,
        session_uuid: str,
    ) -> SessionDetailResult:
        """Return one owned session and its messages."""

        try:
            conversation = await self.sessions.get_owned_by_uuid(
                user_id=user.id,
                session_uuid=session_uuid,
            )
            if not conversation:
                raise SessionNotFound()
            messages = await self.messages.list_by_session(session_id=conversation.id)
            return SessionDetailResult(
                session=conversation,
                messages=messages,
                message_count=len(messages),
            )
        except SessionNotFound:
            raise
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to load session.") from exc

    async def append_user_message(
        self,
        *,
        user: User,
        session_uuid: str,
        content: str,
    ) -> Message:
        """Append a user-authored message to an owned session."""

        try:
            conversation = await self.sessions.get_owned_by_uuid(
                user_id=user.id,
                session_uuid=session_uuid,
            )
            if not conversation:
                raise SessionNotFound()

            message = await self.messages.create(
                session_id=conversation.id,
                user_id=user.id,
                role="user",
                content=content,
                content_hash=sha256(content.encode("utf-8")).hexdigest(),
            )
            await self.sessions.update_last_message_at(
                conversation=conversation,
                last_message_at=message.created_at,
            )
            await self.session.commit()
            return message
        except SessionNotFound:
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to append message.") from exc

    async def delete_session(
        self,
        *,
        user: User,
        session_uuid: str,
    ) -> None:
        """Soft-delete an owned conversation session."""

        try:
            deleted = await self.sessions.soft_delete_by_uuid(
                session_uuid=session_uuid,
                user_id=user.id,
            )
            if not deleted:
                raise SessionNotFound()
            await self.session.commit()
        except SessionNotFound:
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to delete session.") from exc

    async def update_title(
        self,
        *,
        user: User,
        session_uuid: str,
        title: str,
    ) -> ConversationSession:
        """Update the title of an owned conversation session."""

        trimmed = title.strip()[:255] or None
        try:
            conversation = await self.sessions.get_owned_by_uuid(
                user_id=user.id,
                session_uuid=session_uuid,
            )
            if not conversation:
                raise SessionNotFound()
            conversation = await self.sessions.update_title(
                conversation=conversation,
                title=trimmed or "未命名会话",
            )
            await self.session.commit()
            return conversation
        except SessionNotFound:
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to update session title.") from exc
