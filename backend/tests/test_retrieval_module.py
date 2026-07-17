from __future__ import annotations

import asyncio
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.ai.retrieval.retriever import KnowledgeRetriever
from app.ai.vector_store.memory import InMemoryVectorStore
from app.core.config import Settings
from app.models import Base
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.knowledge_service import KnowledgeService

TEST_JWT_SECRET = "retrieval-module-test-secret-key-with-32-bytes"


class KeywordEmbeddingClient:
    """Predictable embedding client for retrieval behavior tests."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        normalized = text.lower()
        if "refund" in normalized:
            return [1.0, 0.0, 0.0]
        if "billing" in normalized or "invoice" in normalized:
            return [0.0, 1.0, 0.0]
        if "warranty" in normalized:
            return [0.0, 0.0, 1.0]
        return [0.0, 0.0, 0.0]


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        jwt_secret_key=TEST_JWT_SECRET,
        database_url_override="sqlite+aiosqlite://",
        upload_directory=str(tmp_path / "uploads"),
        max_upload_size_mb=1,
        allowed_upload_extensions=".txt,.md,.pdf",
        rag_chunk_size=500,
        rag_chunk_overlap=20,
        rag_top_k=3,
        rag_similarity_threshold=0.5,
        embedding_provider="deterministic",
        embedding_model="test-keyword-embedding",
        chroma_collection_name=f"retrieval-test-{tmp_path.name}",
        vector_store_provider="memory",
    )


@pytest.fixture()
def session_factory(
    settings: Settings,
) -> Generator[async_sessionmaker[AsyncSession]]:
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


async def create_user(session: AsyncSession, email: str) -> User:
    user = await UserRepository(session).create(
        email=email,
        password_hash="bcrypt_sha256$test",
        full_name="Retrieval Tester",
    )
    await session.commit()
    return user


async def upload_text(
    *,
    session: AsyncSession,
    settings: Settings,
    vector_store: InMemoryVectorStore,
    user: User,
    filename: str,
    content: str,
    embedding_client: KeywordEmbeddingClient,
) -> None:
    service = KnowledgeService(
        session=session,
        settings=settings,
        embedding_client=embedding_client,
        vector_store=vector_store,
    )
    upload = UploadFile(
        filename=filename,
        file=__import__("io").BytesIO(content.encode("utf-8")),
    )
    await service.upload_document(user=user, upload_file=upload)


def test_retriever_returns_ranked_citations_and_snapshot(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> None:
        embedding_client = KeywordEmbeddingClient()
        vector_store = InMemoryVectorStore(
            collection_name=settings.chroma_collection_name,
        )
        async with session_factory() as session:
            user = await create_user(session, "retrieval-owner@example.com")
            await upload_text(
                session=session,
                settings=settings,
                vector_store=vector_store,
                user=user,
                filename="refund.txt",
                content="Refund policy allows refunds within 30 days.",
                embedding_client=embedding_client,
            )
            await upload_text(
                session=session,
                settings=settings,
                vector_store=vector_store,
                user=user,
                filename="billing.txt",
                content="Billing invoices are generated monthly.",
                embedding_client=embedding_client,
            )

            retriever = KnowledgeRetriever(
                session=session,
                settings=settings,
                embedding_client=embedding_client,
                vector_store=vector_store,
            )
            result = await retriever.retrieve(
                user=user,
                question="Can I get a refund?",
                top_k=2,
                similarity_threshold=0.5,
            )

        assert [item.citation.original_filename for item in result.items] == [
            "refund.txt"
        ]
        item = result.items[0]
        assert item.rank == 1
        assert item.score == pytest.approx(1.0)
        assert item.citation.chunk_index == 0
        assert item.citation.vector_id.startswith("knowledge:")
        assert "Refund policy" in item.content
        assert result.snapshot.query == "Can I get a refund?"
        assert result.snapshot.top_k == 2
        assert result.snapshot.similarity_threshold == 0.5
        assert result.snapshot.returned_count == 1
        assert result.snapshot.candidates_considered >= 1
        assert result.snapshot.embedding_model == "test-keyword-embedding"
        assert result.snapshot.vector_collection == settings.chroma_collection_name

    asyncio.run(run())


def test_retriever_filters_by_user_and_similarity_threshold(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> None:
    async def run() -> dict[str, Any]:
        embedding_client = KeywordEmbeddingClient()
        vector_store = InMemoryVectorStore(
            collection_name=settings.chroma_collection_name,
        )
        async with session_factory() as session:
            owner = await create_user(session, "retrieval-owner-2@example.com")
            other = await create_user(session, "retrieval-other@example.com")
            await upload_text(
                session=session,
                settings=settings,
                vector_store=vector_store,
                user=other,
                filename="other-refund.txt",
                content="Refund instructions that belong to another tenant.",
                embedding_client=embedding_client,
            )
            await upload_text(
                session=session,
                settings=settings,
                vector_store=vector_store,
                user=owner,
                filename="owner-billing.txt",
                content="Billing invoices belong to the owner tenant.",
                embedding_client=embedding_client,
            )

            retriever = KnowledgeRetriever(
                session=session,
                settings=settings,
                embedding_client=embedding_client,
                vector_store=vector_store,
            )
            isolated_result = await retriever.retrieve(
                user=owner,
                question="refund policy",
                top_k=5,
                similarity_threshold=0.5,
            )
            threshold_result = await retriever.retrieve(
                user=owner,
                question="billing invoice",
                top_k=5,
                similarity_threshold=1.01,
            )
        return {
            "isolated_result": isolated_result,
            "threshold_result": threshold_result,
        }

    results = asyncio.run(run())

    assert results["isolated_result"].items == []
    assert results["isolated_result"].snapshot.returned_count == 0
    assert results["threshold_result"].items == []
    assert results["threshold_result"].snapshot.returned_count == 0
