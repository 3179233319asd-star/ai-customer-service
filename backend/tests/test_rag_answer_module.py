from __future__ import annotations

import asyncio
from collections.abc import Generator
from dataclasses import dataclass
from collections.abc import AsyncIterator
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.ai.llm.base import LLMClient, LLMResponse, LLMStreamChunk, LLMUsage
from app.ai.llm.deterministic import DeterministicLLMClient
from app.ai.prompts.prompt_builder import (
    ConversationTurn,
    PromptBuilder,
    RetrievedContext,
)
from app.ai.retrieval.retriever import (
    RetrievalCitation,
    RetrievalItem,
    RetrievalResult,
    RetrievalSnapshot,
)
from app.core.config import Settings
from app.models import Base
from app.models.user import User
from app.repositories.message_repository import MessageRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.rag_answer_service import RagAnswerService

TEST_JWT_SECRET = "rag-answer-module-test-secret-key-with-32-bytes"


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        app_env="test",
        jwt_secret_key=TEST_JWT_SECRET,
        database_url_override="sqlite+aiosqlite://",
        rag_history_turns=2,
        rag_max_context_tokens=18,
        llm_model="test-llm",
        llm_max_tokens=256,
        llm_temperature=0.1,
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


def test_prompt_builder_keeps_sections_separate_and_controls_context_tokens(
    settings: Settings,
) -> None:
    builder = PromptBuilder(settings=settings)
    prompt = builder.build(
        system_prompt="You are a careful support assistant.",
        business_prompt="Never invent policy details. Cite sources.",
        retrieved_context=[
            RetrievedContext(
                citation_id="C1",
                content="refund " * 20,
                source="refund-policy.txt",
                score=0.91,
            ),
            RetrievedContext(
                citation_id="C2",
                content="billing invoice schedule",
                source="billing.md",
                score=0.88,
            ),
        ],
        conversation_history=[
            ConversationTurn(role="user", content="old question"),
            ConversationTurn(role="assistant", content="old answer"),
            ConversationTurn(role="user", content="newer question"),
        ],
        user_input="Can I get a refund?",
    )

    assert prompt.system_prompt == "You are a careful support assistant."
    assert prompt.business_prompt == "Never invent policy details. Cite sources."
    assert prompt.user_input == "Can I get a refund?"
    assert len(prompt.conversation_history) == 2
    assert prompt.conversation_history[0].content == "old answer"
    assert prompt.retrieved_context[0].citation_id == "C1"
    assert prompt.context_token_count <= settings.rag_max_context_tokens

    messages = prompt.to_chat_messages()
    assert messages[0]["role"] == "system"
    assert "You are a careful support assistant." in messages[0]["content"]
    assert "Business instructions" in messages[1]["content"]
    assert "Retrieved context" in messages[2]["content"]
    assert messages[-1] == {"role": "user", "content": "Can I get a refund?"}


def test_prompt_builder_adds_empty_retrieval_fallback_strategy(
    settings: Settings,
) -> None:
    builder = PromptBuilder(settings=settings)
    prompt = builder.build(
        retrieved_context=[],
        conversation_history=[],
        user_input="What is your enterprise SLA?",
    )

    messages = prompt.to_chat_messages()
    retrieved_context_message = messages[2]["content"]
    final_template = prompt.to_prompt_template()

    assert "Retrieval status: EMPTY" in retrieved_context_message
    assert "knowledge base does not contain relevant information" in retrieved_context_message
    assert "## System Prompt" in final_template
    assert "## Business Prompt" in final_template
    assert "## Conversation History" in final_template
    assert "## Retrieved Context" in final_template
    assert "## User Question" in final_template


def test_prompt_builder_marks_context_overflow_and_truncates_with_notice(
    settings: Settings,
) -> None:
    builder = PromptBuilder(settings=settings)
    prompt = builder.build(
        retrieved_context=[
            RetrievedContext(
                citation_id="C1",
                content="one two three four five six seven eight nine ten "
                "eleven twelve thirteen fourteen fifteen sixteen seventeen "
                "eighteen nineteen twenty",
                source="long-policy.md",
                score=0.92,
            ),
            RetrievedContext(
                citation_id="C2",
                content="secondary policy context",
                source="secondary-policy.md",
                score=0.81,
            ),
        ],
        conversation_history=[],
        user_input="Summarize the policy.",
    )

    context_message = prompt.to_chat_messages()[2]["content"]

    assert prompt.context_overflow is True
    assert prompt.omitted_context_count == 1
    assert "Context overflow: YES" in context_message
    assert "Context truncated to fit prompt token budget." in context_message
    assert "secondary-policy.md" not in context_message


def test_default_prompt_contains_optimization_rules(
    settings: Settings,
) -> None:
    builder = PromptBuilder(settings=settings)
    prompt = builder.build(
        retrieved_context=[
            RetrievedContext(
                citation_id="C1",
                content="Refunds are available within 30 days.",
                source="refund-policy.txt",
                score=0.96,
            )
        ],
        conversation_history=[],
        user_input="Can I get a refund?",
    )

    business_prompt = prompt.business_prompt.lower()

    assert "do not invent" in business_prompt
    assert "if retrieved sources conflict" in business_prompt
    assert "empty retrieval" in business_prompt
    assert "concise" in business_prompt
    assert "token budget" in business_prompt


@dataclass
class FakeRetriever:
    result: RetrievalResult
    question_seen: str | None = None

    async def retrieve(
        self,
        *,
        user: User,
        question: str,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
    ) -> RetrievalResult:
        self.question_seen = question
        return self.result


class CapturingLLMClient(LLMClient):
    def __init__(self) -> None:
        self.messages_seen: list[dict[str, str]] = []
        self.call_count = 0
        self.suggestion_prompt: list[dict[str, str]] | None = None

    async def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        self.call_count += 1
        if self.call_count == 1:
            self.messages_seen = messages
        else:
            self.suggestion_prompt = messages
        return LLMResponse(
            content="Refunds are available within 30 days. [C1]",
            model=model,
            usage=LLMUsage(prompt_tokens=40, completion_tokens=9),
            finish_reason="stop",
        )


class CapturingStreamingLLMClient(CapturingLLMClient):
    async def stream(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[LLMStreamChunk]:
        self.call_count += 1
        if self.call_count == 1:
            self.messages_seen = messages
        yield LLMStreamChunk(content="Refunds are ")
        yield LLMStreamChunk(content="available. [C1]")
        yield LLMStreamChunk(
            model=model,
            usage=LLMUsage(prompt_tokens=42, completion_tokens=4),
            finish_reason="stop",
        )


async def create_user_and_session(
    session: AsyncSession,
) -> tuple[User, str]:
    user = await UserRepository(session).create(
        email="rag-owner@example.com",
        password_hash="bcrypt_sha256$test",
        full_name="RAG Tester",
    )
    conversation = await SessionRepository(session).create(
        user_id=user.id,
        title="Refund question",
    )
    messages = MessageRepository(session)
    await messages.create(
        session_id=conversation.id,
        user_id=user.id,
        role="user",
        content="Earlier refund question",
    )
    await messages.create(
        session_id=conversation.id,
        user_id=None,
        role="assistant",
        content="Earlier refund answer",
    )
    await session.commit()
    return user, conversation.uuid


def test_rag_answer_service_builds_prompt_and_returns_citations(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, Any]:
        citation = RetrievalCitation(
            document_uuid="doc-uuid",
            chunk_uuid="chunk-uuid",
            original_filename="refund-policy.txt",
            chunk_index=0,
            vector_id="knowledge:doc-uuid:chunk-uuid",
            page_number=None,
            section_title="Refunds",
        )
        retrieval_result = RetrievalResult(
            items=[
                RetrievalItem(
                    rank=1,
                    score=0.97,
                    content="Customers can request refunds within 30 days.",
                    token_count=7,
                    citation=citation,
                )
            ],
            snapshot=RetrievalSnapshot(
                query="Can I get a refund?",
                top_k=5,
                similarity_threshold=0.35,
                candidates_considered=1,
                returned_count=1,
                embedding_model="test-embedding",
                vector_collection="default",
            ),
        )
        fake_retriever = FakeRetriever(result=retrieval_result)
        llm_client = CapturingLLMClient()

        async with session_factory() as session:
            user, session_uuid = await create_user_and_session(session)
            service = RagAnswerService(
                session=session,
                settings=settings,
                retriever=fake_retriever,
                llm_client=llm_client,
            )
            result = await service.answer_question(
                user=user,
                session_uuid=session_uuid,
                question="Can I get a refund?",
            )
        return {
            "result": result,
            "retriever": fake_retriever,
            "llm_client": llm_client,
        }

    outcome = asyncio.run(run())
    result = outcome["result"]
    llm_client = outcome["llm_client"]

    assert outcome["retriever"].question_seen == "Can I get a refund?"
    assert result.answer == "Refunds are available within 30 days. [C1]"
    assert result.model_name == "test-llm"
    assert result.prompt_tokens == 40
    assert result.completion_tokens == 9
    assert result.finish_reason == "stop"
    assert result.citations[0]["citation_id"] == "C1"
    assert result.citations[0]["original_filename"] == "refund-policy.txt"
    assert result.retrieval_snapshot["returned_count"] == 1
    assert any("Earlier refund answer" in item["content"] for item in llm_client.messages_seen)
    assert any("Customers can request refunds" in item["content"] for item in llm_client.messages_seen)


def test_rag_answer_service_uses_latest_conversation_history(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> CapturingLLMClient:
        retrieval_result = RetrievalResult(
            items=[],
            snapshot=RetrievalSnapshot(
                query="latest question",
                top_k=5,
                similarity_threshold=0.35,
                candidates_considered=0,
                returned_count=0,
                embedding_model="test-embedding",
                vector_collection="default",
            ),
        )
        llm_client = CapturingLLMClient()
        async with session_factory() as session:
            user = await UserRepository(session).create(
                email="latest-history@example.com",
                password_hash="bcrypt_sha256$test",
                full_name="History Tester",
            )
            conversation = await SessionRepository(session).create(
                user_id=user.id,
                title="Long history",
            )
            messages = MessageRepository(session)
            for index in range(1, 7):
                await messages.create(
                    session_id=conversation.id,
                    user_id=user.id if index % 2 else None,
                    role="user" if index % 2 else "assistant",
                    content=f"history message {index}",
                )
            await session.commit()

            service = RagAnswerService(
                session=session,
                settings=settings,
                retriever=FakeRetriever(result=retrieval_result),
                llm_client=llm_client,
            )
            await service.answer_question(
                user=user,
                session_uuid=conversation.uuid,
                question="latest question",
            )
        return llm_client

    llm_client = asyncio.run(run())
    prompt_text = "\n".join(message["content"] for message in llm_client.messages_seen)

    assert "history message 5" in prompt_text
    assert "history message 6" in prompt_text
    assert "history message 3" not in prompt_text


def test_deterministic_llm_client_streams_answer_chunks(settings: Settings) -> None:
    async def run() -> list[LLMStreamChunk]:
        client = DeterministicLLMClient()
        return [
            chunk
            async for chunk in client.stream(
                messages=[{"role": "user", "content": "Can I get a refund?"}],
                model=settings.llm_model,
                max_tokens=settings.llm_max_tokens,
                temperature=settings.llm_temperature,
            )
        ]

    chunks = asyncio.run(run())

    assert "".join(chunk.content for chunk in chunks).startswith(
        "The knowledge base does not contain enough information"
    )
    assert chunks[-1].model == settings.llm_model
    assert chunks[-1].usage is not None
    assert chunks[-1].usage.completion_tokens > 0
    assert chunks[-1].finish_reason == "stop"


def test_rag_answer_service_streams_metadata_deltas_and_final_usage(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, Any]:
        citation = RetrievalCitation(
            document_uuid="doc-uuid",
            chunk_uuid="chunk-uuid",
            original_filename="refund-policy.txt",
            chunk_index=0,
            vector_id="knowledge:doc-uuid:chunk-uuid",
            page_number=None,
            section_title="Refunds",
        )
        retrieval_result = RetrievalResult(
            items=[
                RetrievalItem(
                    rank=1,
                    score=0.97,
                    content="Customers can request refunds within 30 days.",
                    token_count=7,
                    citation=citation,
                )
            ],
            snapshot=RetrievalSnapshot(
                query="Can I get a refund?",
                top_k=5,
                similarity_threshold=0.35,
                candidates_considered=1,
                returned_count=1,
                embedding_model="test-embedding",
                vector_collection="default",
            ),
        )
        fake_retriever = FakeRetriever(result=retrieval_result)
        llm_client = CapturingStreamingLLMClient()
        async with session_factory() as session:
            user, _ = await create_user_and_session(session)
            history = await MessageRepository(session).list_by_session(session_id=1)
            service = RagAnswerService(
                session=session,
                settings=settings,
                retriever=fake_retriever,
                llm_client=llm_client,
            )
            events = [
                event
                async for event in service.stream_answer(
                    user=user,
                    question="Can I get a refund?",
                    history_messages=history,
                )
            ]
        return {
            "events": events,
            "retriever": fake_retriever,
            "llm_client": llm_client,
        }

    outcome = asyncio.run(run())
    events = outcome["events"]

    assert outcome["retriever"].question_seen == "Can I get a refund?"
    assert events[0].model_name == "test-llm"
    assert events[0].citations[0]["citation_id"] == "C1"
    assert events[0].retrieval_snapshot["returned_count"] == 1
    assert [event.content for event in events[1:3]] == [
        "Refunds are ",
        "available. [C1]",
    ]
    assert events[-1].prompt_tokens == 42
    assert events[-1].completion_tokens == 4
    assert events[-1].finish_reason == "stop"
    prompt_text = "\n".join(
        message["content"] for message in outcome["llm_client"].messages_seen
    )
    assert "Customers can request refunds" in prompt_text
