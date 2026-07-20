from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from collections.abc import Generator

import pytest
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.exceptions import DailyLimitExceeded, ServiceUnavailable, SessionNotFound
from app.models import Base
from app.models.message import Message
from app.models.user import User
from app.repositories.message_repository import MessageRepository
from app.repositories.daily_usage_repository import DailyUsageRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.chat_service import ChatService
from app.services.rag_answer_service import (
    RagAnswerResult,
    RagStreamDelta,
    RagStreamEnd,
    RagStreamStart,
)

TEST_JWT_SECRET = "chat-module-test-secret-key-with-32-bytes"

FAKE_INTENT: dict[str, object] = {
    "intent": "product_inquiry",
    "confidence": 0.95,
    "skipped_retrieval": False,
}


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        app_env="test",
        jwt_secret_key=TEST_JWT_SECRET,
        database_url_override="sqlite+aiosqlite://",
        rag_history_turns=2,
        llm_model="test-chat-llm",
    )


@pytest.fixture()
def session_factory() -> Generator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    async def create() -> async_sessionmaker[AsyncSession]:
        factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        return factory

    factory = asyncio.run(create())
    try:
        yield factory
    finally:
        asyncio.run(engine.dispose())


class FakeRagAnswerService:
    def __init__(self) -> None:
        self.question_seen: str | None = None
        self.history_seen: list[Message] = []

    async def generate_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> RagAnswerResult:
        self.question_seen = question
        self.history_seen = history_messages
        return RagAnswerResult(
            answer="Refunds are available within 30 days. [C1]",
            model_name="test-chat-llm",
            prompt_tokens=55,
            completion_tokens=11,
            finish_reason="stop",
            citations=[
                {
                    "citation_id": "C1",
                    "original_filename": "refund-policy.txt",
                    "chunk_uuid": "chunk-uuid",
                }
            ],
            retrieval_snapshot={
                "query": question,
                "returned_count": 1,
                "vector_collection": "default",
            },
            intent=FAKE_INTENT,
            suggestions=[],
        )


class FailingRagAnswerService:
    async def generate_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> RagAnswerResult:
        raise ServiceUnavailable("Unable to generate RAG answer.")


class FakeStreamingRagAnswerService(FakeRagAnswerService):
    async def stream_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> AsyncIterator[RagStreamStart | RagStreamDelta | RagStreamEnd]:
        self.question_seen = question
        self.history_seen = history_messages
        yield RagStreamStart(
            model_name="test-chat-llm",
            citations=[
                {
                    "citation_id": "C1",
                    "original_filename": "refund-policy.txt",
                    "chunk_uuid": "chunk-uuid",
                }
            ],
            retrieval_snapshot={
                "query": question,
                "returned_count": 1,
                "vector_collection": "default",
            },
            intent=FAKE_INTENT,
        )
        yield RagStreamDelta(content="Refunds are ")
        yield RagStreamDelta(content="available within 30 days. [C1]")
        yield RagStreamEnd(
            model_name="test-chat-llm",
            prompt_tokens=55,
            completion_tokens=11,
            finish_reason="stop",
            citations=[
                {
                    "citation_id": "C1",
                    "original_filename": "refund-policy.txt",
                    "chunk_uuid": "chunk-uuid",
                }
            ],
            retrieval_snapshot={
                "query": question,
                "returned_count": 1,
                "vector_collection": "default",
            },
            intent=FAKE_INTENT,
            suggestions=[],
        )


class FailingStreamingRagAnswerService:
    async def stream_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> AsyncIterator[RagStreamStart | RagStreamDelta | RagStreamEnd]:
        raise ServiceUnavailable("Unable to stream RAG answer.")
        yield


class SlowStreamingRagAnswerService:
    async def stream_answer(
        self,
        *,
        user: User,
        question: str,
        history_messages: list[Message],
    ) -> AsyncIterator[RagStreamStart | RagStreamDelta | RagStreamEnd]:
        yield RagStreamStart(
            model_name="test-chat-llm",
            citations=[],
            retrieval_snapshot={"query": question, "returned_count": 0},
            intent=FAKE_INTENT,
        )
        await asyncio.sleep(0.05)
        yield RagStreamDelta(content="late")
        yield RagStreamEnd(
            model_name="test-chat-llm",
            prompt_tokens=1,
            completion_tokens=1,
            finish_reason="stop",
            citations=[],
            retrieval_snapshot={"query": question, "returned_count": 0},
            intent=FAKE_INTENT,
        )


async def create_user(
    session: AsyncSession,
    *,
    email: str,
) -> User:
    return await UserRepository(session).create(
        email=email,
        password_hash="bcrypt_sha256$test",
        full_name="Chat Tester",
    )


def test_chat_service_persists_user_and_assistant_messages(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, object]:
        fake_rag = FakeRagAnswerService()
        async with session_factory() as session:
            user = await create_user(session, email="chat-owner@example.com")
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Refund chat",
            )
            await MessageRepository(session).create(
                session_id=conversation.id,
                user_id=user.id,
                role="user",
                content="Earlier question",
            )
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=fake_rag,
            )
            result = await service.create_chat_turn(
                user=user,
                session_uuid=conversation.uuid,
                content="Can I get a refund?",
            )
            messages = await MessageRepository(session).list_by_session(
                session_id=conversation.id,
            )
            await session.refresh(conversation)
            return {
                "result": result,
                "messages": messages,
                "conversation_last_message_at": conversation.last_message_at,
                "fake_rag": fake_rag,
            }

    outcome = asyncio.run(run())
    result = outcome["result"]
    messages = outcome["messages"]
    fake_rag = outcome["fake_rag"]

    assert fake_rag.question_seen == "Can I get a refund?"
    assert [message.content for message in fake_rag.history_seen] == ["Earlier question"]
    assert len(messages) == 3
    assert messages[-2].role == "user"
    assert messages[-2].content == "Can I get a refund?"
    assert messages[-2].content_hash is not None
    assert messages[-1].role == "assistant"
    assert messages[-1].user_id is None
    assert messages[-1].content == "Refunds are available within 30 days. [C1]"
    assert messages[-1].model_name == "test-chat-llm"
    assert messages[-1].prompt_tokens == 55
    assert messages[-1].completion_tokens == 11
    assert messages[-1].finish_reason == "stop"
    assert messages[-1].citations[0]["citation_id"] == "C1"
    assert messages[-1].retrieval_snapshot["returned_count"] == 1
    assert outcome["conversation_last_message_at"] == messages[-1].created_at
    assert result.user_message.uuid == messages[-2].uuid
    assert result.assistant_message.uuid == messages[-1].uuid


def test_chat_service_increments_daily_usage_after_successful_turn(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, int]:
        async with session_factory() as session:
            user = await create_user(session, email="usage-chat@example.com")
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Usage chat",
            )
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=FakeRagAnswerService(),
            )
            await service.create_chat_turn(
                user=user,
                session_uuid=conversation.uuid,
                content="Can I get a refund?",
            )
            usage = await DailyUsageRepository(session).get_today_for_user(
                user_id=user.id,
            )
            assert usage is not None
            return {
                "message_count": usage.message_count,
                "assistant_message_count": usage.assistant_message_count,
                "retrieval_count": usage.retrieval_count,
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "llm_request_count": usage.llm_request_count,
            }

    assert asyncio.run(run()) == {
        "message_count": 1,
        "assistant_message_count": 1,
        "retrieval_count": 1,
        "prompt_tokens": 55,
        "completion_tokens": 11,
        "llm_request_count": 1,
    }


def test_chat_service_rejects_chat_when_daily_limit_is_reached(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> int:
        limited_settings = settings.model_copy(update={"daily_question_limit": 1})
        async with session_factory() as session:
            user = await create_user(session, email="limit-chat@example.com")
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Limit chat",
            )
            await DailyUsageRepository(session).increment_chat_success(
                user_id=user.id,
                prompt_tokens=10,
                completion_tokens=5,
            )
            await session.commit()

            service = ChatService(
                session=session,
                settings=limited_settings,
                rag_answer_service=FakeRagAnswerService(),
            )
            with pytest.raises(DailyLimitExceeded):
                await service.create_chat_turn(
                    user=user,
                    session_uuid=conversation.uuid,
                    content="Can I ask more?",
                )
            return await MessageRepository(session).count_by_session(
                session_id=conversation.id,
            )

    assert asyncio.run(run()) == 0


def test_chat_service_rejects_cross_user_session(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> None:
        async with session_factory() as session:
            owner = await create_user(session, email="owner-chat@example.com")
            intruder = await create_user(session, email="intruder-chat@example.com")
            conversation = await SessionRepository(session).create(
                user_id=owner.id,
                title="Private chat",
            )
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=FakeRagAnswerService(),
            )
            await service.create_chat_turn(
                user=intruder,
                session_uuid=conversation.uuid,
                content="Can I see this?",
            )

    with pytest.raises(SessionNotFound):
        asyncio.run(run())


def test_chat_service_rolls_back_user_message_when_answer_generation_fails(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> int:
        async with session_factory() as session:
            user = await create_user(session, email="rollback-chat@example.com")
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Rollback chat",
            )
            conversation_id = conversation.id
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=FailingRagAnswerService(),
            )
            with pytest.raises(ServiceUnavailable):
                await service.create_chat_turn(
                    user=user,
                    session_uuid=conversation.uuid,
                    content="Will this persist?",
                )
            return await MessageRepository(session).count_by_session(
                session_id=conversation_id,
            )

    assert asyncio.run(run()) == 0


def test_chat_service_increments_llm_error_when_generation_fails(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, int]:
        async with session_factory() as session:
            user = await create_user(session, email="error-usage-chat@example.com")
            user_id = user.id
            conversation = await SessionRepository(session).create(
                user_id=user_id,
                title="Error usage chat",
            )
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=FailingRagAnswerService(),
            )
            with pytest.raises(ServiceUnavailable):
                await service.create_chat_turn(
                    user=user,
                    session_uuid=conversation.uuid,
                    content="Will this error?",
                )
            usage = await DailyUsageRepository(session).get_today_for_user(
                user_id=user_id,
            )
            assert usage is not None
            return {
                "message_count": usage.message_count,
                "assistant_message_count": usage.assistant_message_count,
                "llm_error_count": usage.llm_error_count,
            }

    assert asyncio.run(run()) == {
        "message_count": 0,
        "assistant_message_count": 0,
        "llm_error_count": 1,
    }


def test_chat_service_stream_persists_messages_after_done(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, object]:
        fake_rag = FakeStreamingRagAnswerService()
        async with session_factory() as session:
            user = await create_user(session, email="stream-chat@example.com")
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Streaming chat",
            )
            await MessageRepository(session).create(
                session_id=conversation.id,
                user_id=user.id,
                role="user",
                content="Earlier question",
            )
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=fake_rag,
            )
            events = [
                event
                async for event in service.stream_chat_turn(
                    user=user,
                    session_uuid=conversation.uuid,
                    content="Can I get a refund?",
                    heartbeat_seconds=None,
                    timeout_seconds=None,
                )
            ]
            messages = await MessageRepository(session).list_by_session(
                session_id=conversation.id,
            )
            await session.refresh(conversation)
            return {
                "events": events,
                "messages": messages,
                "fake_rag": fake_rag,
                "last_message_at": conversation.last_message_at,
            }

    outcome = asyncio.run(run())
    events = outcome["events"]
    messages = outcome["messages"]
    fake_rag = outcome["fake_rag"]

    assert fake_rag.question_seen == "Can I get a refund?"
    assert [message.content for message in fake_rag.history_seen] == ["Earlier question"]
    assert [event.event for event in events] == ["metadata", "delta", "delta", "done"]
    assert events[0].data["user_message_uuid"]
    assert events[0].data["model_name"] == "test-chat-llm"
    assert events[0].data["citations"][0]["citation_id"] == "C1"
    assert events[1].data["content"] == "Refunds are "
    assert events[2].data["content"] == "available within 30 days. [C1]"
    assert events[-1].data["assistant_message_uuid"]
    assert events[-1].data["finish_reason"] == "stop"
    assert len(messages) == 3
    assert messages[-2].role == "user"
    assert messages[-2].content == "Can I get a refund?"
    assert messages[-1].role == "assistant"
    assert messages[-1].content == "Refunds are available within 30 days. [C1]"
    assert messages[-1].model_name == "test-chat-llm"
    assert messages[-1].prompt_tokens == 55
    assert messages[-1].completion_tokens == 11
    assert messages[-1].citations[0]["citation_id"] == "C1"
    assert outcome["last_message_at"] == messages[-1].created_at


def test_chat_service_stream_rolls_back_user_message_when_generation_fails(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> int:
        async with session_factory() as session:
            user = await create_user(session, email="stream-rollback@example.com")
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Streaming rollback",
            )
            conversation_id = conversation.id
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=FailingStreamingRagAnswerService(),
            )
            with pytest.raises(ServiceUnavailable):
                [
                    event
                    async for event in service.stream_chat_turn(
                        user=user,
                        session_uuid=conversation.uuid,
                        content="Will this persist?",
                        heartbeat_seconds=None,
                        timeout_seconds=None,
                    )
                ]
            return await MessageRepository(session).count_by_session(
                session_id=conversation_id,
            )

    assert asyncio.run(run()) == 0


def test_chat_service_stream_increments_llm_error_when_generation_fails(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, int]:
        async with session_factory() as session:
            user = await create_user(session, email="stream-error-usage@example.com")
            user_id = user.id
            conversation = await SessionRepository(session).create(
                user_id=user_id,
                title="Streaming error usage",
            )
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=FailingStreamingRagAnswerService(),
            )
            with pytest.raises(ServiceUnavailable):
                [
                    event
                    async for event in service.stream_chat_turn(
                        user=user,
                        session_uuid=conversation.uuid,
                        content="Will streaming error?",
                        heartbeat_seconds=None,
                        timeout_seconds=None,
                    )
                ]
            usage = await DailyUsageRepository(session).get_today_for_user(
                user_id=user_id,
            )
            assert usage is not None
            return {
                "message_count": usage.message_count,
                "assistant_message_count": usage.assistant_message_count,
                "llm_error_count": usage.llm_error_count,
            }

    assert asyncio.run(run()) == {
        "message_count": 0,
        "assistant_message_count": 0,
        "llm_error_count": 1,
    }


def test_chat_service_stream_timeout_rolls_back_user_message(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> int:
        async with session_factory() as session:
            user = await create_user(session, email="stream-timeout@example.com")
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Streaming timeout",
            )
            conversation_id = conversation.id
            await session.commit()

            service = ChatService(
                session=session,
                settings=settings,
                rag_answer_service=SlowStreamingRagAnswerService(),
            )
            with pytest.raises(ServiceUnavailable):
                [
                    event
                    async for event in service.stream_chat_turn(
                        user=user,
                        session_uuid=conversation.uuid,
                        content="Will this time out?",
                        heartbeat_seconds=None,
                        timeout_seconds=0.02,
                    )
                ]
            return await MessageRepository(session).count_by_session(
                session_id=conversation_id,
            )

    assert asyncio.run(run()) == 0
