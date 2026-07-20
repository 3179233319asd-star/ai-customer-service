from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from hashlib import sha256
from typing import Protocol

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import DailyLimitExceeded, ServiceUnavailable, SessionNotFound
from app.models.message import Message
from app.models.user import User
from app.repositories.daily_usage_repository import DailyUsageRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.session_repository import SessionRepository
from app.services.rag_answer_service import (
    RagAnswerResult,
    RagAnswerService,
    RagStreamDelta,
    RagStreamEnd,
    RagStreamStart,
)


class RagAnswerGenerator(Protocol):
    """Boundary needed by chat orchestration to generate one assistant answer."""

    async def generate_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> RagAnswerResult:
        """Generate an answer from a question and prior conversation history."""

    async def stream_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> AsyncIterator[RagStreamStart | RagStreamDelta | RagStreamEnd]:
        """Stream an answer from a question and prior conversation history."""


@dataclass(frozen=True)
class ChatTurnResult:
    """Persisted user and assistant messages for one chat turn."""

    user_message: Message
    assistant_message: Message


@dataclass(frozen=True)
class ChatStreamEvent:
    """SSE-ready chat stream event."""

    event: str
    data: dict[str, object]


class ChatService:
    """Application service for one non-streaming RAG chat turn."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        rag_answer_service: RagAnswerGenerator | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.sessions = SessionRepository(session)
        self.messages = MessageRepository(session)
        self.daily_usage = DailyUsageRepository(session)
        self.rag_answer_service = rag_answer_service or RagAnswerService(
            session=session,
            settings=settings,
        )

    async def create_chat_turn(
        self,
        *,
        user: User,
        session_uuid: str,
        content: str,
    ) -> ChatTurnResult:
        """Persist a user question and its assistant answer atomically."""

        question = content.strip()
        user_id = user.id
        try:
            conversation = await self.sessions.get_owned_by_uuid(
                user_id=user_id,
                session_uuid=session_uuid,
            )
            if conversation is None:
                raise SessionNotFound()
            await self._enforce_daily_limit(user_id=user_id)

            history_messages = await self.sessions.list_recent_messages(
                session_id=conversation.id,
                limit=max(
                    self.settings.rag_history_turns * 2,
                    self.settings.rag_history_turns,
                ),
            )
            answer = await self.rag_answer_service.generate_answer(
                user=user,
                question=question,
                history_messages=history_messages,
            )
            user_message = await self.messages.create(
                session_id=conversation.id,
                user_id=user_id,
                role="user",
                content=question,
                content_hash=sha256(question.encode("utf-8")).hexdigest(),
                metadata_json=answer.intent,
            )
            assistant_message = await self.messages.create(
                session_id=conversation.id,
                user_id=None,
                role="assistant",
                content=answer.answer,
                model_name=answer.model_name,
                prompt_tokens=answer.prompt_tokens,
                completion_tokens=answer.completion_tokens,
                finish_reason=answer.finish_reason,
                citations=answer.citations,
                retrieval_snapshot=answer.retrieval_snapshot,
            )
            await self.sessions.update_last_message_at(
                conversation=conversation,
                last_message_at=assistant_message.created_at,
            )
            await self.daily_usage.increment_chat_success(
                user_id=user_id,
                prompt_tokens=answer.prompt_tokens,
                completion_tokens=answer.completion_tokens,
                retrieval_count=self._extract_retrieval_count(answer.retrieval_snapshot),
            )
            await self.session.commit()
            return ChatTurnResult(
                user_message=user_message,
                assistant_message=assistant_message,
            )
        except SessionNotFound:
            raise
        except DailyLimitExceeded:
            raise
        except ServiceUnavailable:
            await self.session.rollback()
            await self._record_llm_error(user_id=user_id)
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to create chat turn.") from exc

    async def ensure_owned_session(
        self,
        *,
        user: User,
        session_uuid: str,
    ) -> None:
        """Raise if the current user cannot access the session."""

        try:
            conversation = await self.sessions.get_owned_by_uuid(
                user_id=user.id,
                session_uuid=session_uuid,
            )
        except SQLAlchemyError as exc:
            raise ServiceUnavailable("Unable to validate chat session.") from exc
        if conversation is None:
            raise SessionNotFound()

    async def stream_chat_turn(
        self,
        *,
        user: User,
        session_uuid: str,
        content: str,
        heartbeat_seconds: float | None = None,
        timeout_seconds: float | None = None,
        is_disconnected: Callable[[], Awaitable[bool]] | None = None,
    ) -> AsyncIterator[ChatStreamEvent]:
        """Persist a user question, stream an assistant answer, then persist it."""

        question = content.strip()
        user_id = user.id
        timeout = timeout_seconds
        if timeout is None:
            configured_timeout = self.settings.sse_stream_timeout_seconds
            timeout = float(configured_timeout) if configured_timeout > 0 else None
        heartbeat = heartbeat_seconds
        if heartbeat is None:
            configured_heartbeat = self.settings.sse_heartbeat_seconds
            heartbeat = float(configured_heartbeat) if configured_heartbeat > 0 else None

        try:
            async with asyncio.timeout(timeout) if timeout else _null_async_timeout():
                async for event in self._stream_chat_turn_inner(
                    user=user,
                    session_uuid=session_uuid,
                    question=question,
                    heartbeat_seconds=heartbeat,
                    is_disconnected=is_disconnected,
                ):
                    yield event
        except TimeoutError as exc:
            await self.session.rollback()
            await self._record_llm_error(user_id=user_id)
            raise ServiceUnavailable("Chat stream timed out.") from exc
        except asyncio.CancelledError:
            await self.session.rollback()
            raise
        except SessionNotFound:
            raise
        except ServiceUnavailable:
            await self.session.rollback()
            await self._record_llm_error(user_id=user_id)
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to stream chat turn.") from exc

    async def _stream_chat_turn_inner(
        self,
        *,
        user: User,
        session_uuid: str,
        question: str,
        heartbeat_seconds: float | None,
        is_disconnected: Callable[[], Awaitable[bool]] | None,
    ) -> AsyncIterator[ChatStreamEvent]:
        """Internal stream implementation that assumes outer error handling."""

        conversation = await self.sessions.get_owned_by_uuid(
            user_id=user.id,
            session_uuid=session_uuid,
        )
        if conversation is None:
            raise SessionNotFound()
        await self._enforce_daily_limit(user_id=user.id)

        history_messages = await self.sessions.list_recent_messages(
            session_id=conversation.id,
            limit=max(
                self.settings.rag_history_turns * 2,
                self.settings.rag_history_turns,
            ),
        )
        user_message = await self.messages.create(
            session_id=conversation.id,
            user_id=user.id,
            role="user",
            content=question,
            content_hash=sha256(question.encode("utf-8")).hexdigest(),
        )

        answer_parts: list[str] = []
        metadata: RagStreamStart | None = None
        final: RagStreamEnd | None = None
        chunks_since_heartbeat = 0
        async for rag_event in self.rag_answer_service.stream_answer(
            user=user,
            question=question,
            history_messages=history_messages,
        ):
            if is_disconnected is not None and await is_disconnected():
                raise ServiceUnavailable("Client disconnected during chat stream.")
            if isinstance(rag_event, RagStreamStart):
                metadata = rag_event
                yield ChatStreamEvent(
                    event="metadata",
                    data={
                        "retry": 3000,
                        "user_message_uuid": user_message.uuid,
                        "model_name": rag_event.model_name,
                        "citations": rag_event.citations,
                        "retrieval_snapshot": rag_event.retrieval_snapshot,
                        "intent": rag_event.intent,
                    },
                )
            elif isinstance(rag_event, RagStreamDelta):
                answer_parts.append(rag_event.content)
                chunks_since_heartbeat += 1
                yield ChatStreamEvent(
                    event="delta",
                    data={"content": rag_event.content},
                )
                if heartbeat_seconds is not None and chunks_since_heartbeat >= 20:
                    chunks_since_heartbeat = 0
                    yield ChatStreamEvent(
                        event="heartbeat",
                        data={"interval_seconds": heartbeat_seconds},
                    )
            elif isinstance(rag_event, RagStreamEnd):
                final = rag_event

        if final is None:
            raise ServiceUnavailable("Chat stream ended before final metadata.")
        # Persist intent on the user message after streaming completes
        if metadata is not None:
            user_message.metadata_json = metadata.intent
            self.session.add(user_message)
        assistant_message = await self.messages.create(
            session_id=conversation.id,
            user_id=None,
            role="assistant",
            content="".join(answer_parts),
            model_name=final.model_name,
            prompt_tokens=final.prompt_tokens,
            completion_tokens=final.completion_tokens,
            finish_reason=final.finish_reason,
            citations=final.citations,
            retrieval_snapshot=final.retrieval_snapshot,
        )
        await self.sessions.update_last_message_at(
            conversation=conversation,
            last_message_at=assistant_message.created_at,
        )
        await self.daily_usage.increment_chat_success(
            user_id=user.id,
            prompt_tokens=final.prompt_tokens,
            completion_tokens=final.completion_tokens,
            retrieval_count=self._extract_retrieval_count(final.retrieval_snapshot),
        )
        await self.session.commit()
        yield ChatStreamEvent(
            event="done",
            data={
                "assistant_message_uuid": assistant_message.uuid,
                "model_name": final.model_name,
                "prompt_tokens": final.prompt_tokens,
                "completion_tokens": final.completion_tokens,
                "finish_reason": final.finish_reason,
                "citations": metadata.citations if metadata is not None else final.citations,
                "retrieval_snapshot": (
                    metadata.retrieval_snapshot
                    if metadata is not None
                    else final.retrieval_snapshot
                ),
                "intent": (
                    metadata.intent
                    if metadata is not None
                    else final.intent
                ),
                "suggestions": final.suggestions,
            },
        )

    @staticmethod
    def _extract_retrieval_count(snapshot: dict[str, object]) -> int:
        """Extract returned_count from a retrieval snapshot dict."""

        count = snapshot.get("returned_count", 1)
        if isinstance(count, int) and count > 0:
            return count
        return 1

    async def _enforce_daily_limit(self, *, user_id: int) -> None:
        """Reject a chat turn when the user's daily question limit is exhausted."""

        usage = await self.daily_usage.get_today_for_user(user_id=user_id)
        used_messages = usage.message_count if usage is not None else 0
        if used_messages >= self.settings.daily_question_limit:
            raise DailyLimitExceeded()

    async def _record_llm_error(self, *, user_id: int) -> None:
        """Best-effort LLM error accounting after rolling back a failed chat turn."""

        try:
            await self.daily_usage.increment_llm_error(user_id=user_id)
            await self.session.commit()
        except SQLAlchemyError:
            await self.session.rollback()


class _null_async_timeout:
    """No-op async context manager matching asyncio.timeout shape."""

    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *args: object) -> None:
        return None
