from __future__ import annotations

import asyncio
import sys
import types
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any
from types import SimpleNamespace

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db_session
from app.core.config import Settings
from app.main import create_app
from app.models import Base
from app.models.user import User
from app.services.knowledge_service import KnowledgeService

TEST_JWT_SECRET = "knowledge-module-test-secret-key-with-32-bytes"


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async def override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    settings = Settings(
        app_env="test",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_access_token_expire_minutes=30,
        database_url_override="sqlite+aiosqlite://",
        upload_directory=str(tmp_path / "uploads"),
        max_upload_size_mb=1,
        allowed_upload_extensions=".txt,.md,.pdf",
        rag_chunk_size=80,
        rag_chunk_overlap=10,
        embedding_provider="deterministic",
        embedding_model="test-embedding",
        chroma_collection_name="test-knowledge",
        vector_store_provider="memory",
        llm_provider="deterministic",
        llm_model="test-chat-llm",
    )
    app = create_app(settings)
    app.dependency_overrides[get_db_session] = override_get_db_session

    async def create_schema() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def dispose() -> None:
        await engine.dispose()

    asyncio.run(create_schema())
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        asyncio.run(dispose())


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def register_user(
    client: TestClient,
    email: str = "knowledge@example.com",
    password: str = "StrongPass123!",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Knowledge Tester",
        },
    )
    assert response.status_code == 201
    return response.json()["data"]


def register_admin_user(
    client: TestClient,
    email: str = "admin@example.com",
    password: str = "StrongPass123!",
) -> dict[str, Any]:
    """Register a user and promote to admin role."""
    auth_data = register_user(client, email, password)

    async def promote() -> None:
        from app.api.deps import get_db_session as gds
        from sqlalchemy import update

        override = client.app.dependency_overrides.get(gds)
        if override is None:
            return
        async for session in override():
            await session.execute(
                update(User)
                .where(User.uuid == auth_data["user"]["uuid"])
                .values(role="admin"),
            )
            await session.commit()
            break

    asyncio.run(promote())
    return auth_data


def upload_document(
    client: TestClient,
    access_token: str,
    filename: str,
    content: bytes,
    content_type: str = "text/plain",
) -> Response:
    return client.post(
        "/api/v1/knowledge/documents",
        headers=auth_headers(access_token),
        files={"file": (filename, content, content_type)},
    )


def delete_document(
    client: TestClient,
    access_token: str,
    document_uuid: str,
) -> Response:
    return client.delete(
        f"/api/v1/knowledge/documents/{document_uuid}",
        headers=auth_headers(access_token),
    )


def test_upload_document_requires_authentication(client: TestClient) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("faq.txt", b"Shipping FAQ", "text/plain")},
    )

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_upload_txt_document_embeds_chunks_and_marks_document_ready(
    client: TestClient,
) -> None:
    auth_data = register_user(client)
    content = (
        "Refund policy\n\n"
        "Customers can request a refund within 30 days when the order is eligible. "
        "Agents must cite the refund policy before promising a refund. "
        "Escalate disputed refund cases to a human support agent."
    ).encode("utf-8")

    response = upload_document(
        client,
        auth_data["access_token"],
        "refund-policy.txt",
        content,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    document = body["data"]["document"]
    assert document["uuid"]
    assert document["original_filename"] == "refund-policy.txt"
    assert document["file_type"] == "txt"
    assert document["file_size_bytes"] == len(content)
    assert document["status"] == "ready"
    assert document["chunk_count"] >= 2
    assert document["parser_version"] == "manual-parser-v1"
    assert len(document["chunks"]) == document["chunk_count"]
    assert document["chunks"][0]["chunk_index"] == 0
    assert "Refund policy" in document["chunks"][0]["content"]
    assert all(
            chunk["vector_collection"] == "default"
            and chunk["vector_id"].startswith("knowledge:")
            for chunk in document["chunks"]
        )


def test_upload_markdown_document_extracts_section_titles(client: TestClient) -> None:
    auth_data = register_user(client)
    content = (
        "# Billing FAQ\n\n"
        "Invoices are generated on the first day of every month.\n\n"
        "## Failed Payments\n\n"
        "Retry payment collection after confirming the customer's payment method."
    ).encode("utf-8")

    response = upload_document(
        client,
        auth_data["access_token"],
        "billing.md",
        content,
        content_type="text/markdown",
    )

    assert response.status_code == 201
    chunks = response.json()["data"]["document"]["chunks"]
    assert chunks[0]["section_title"] == "Billing FAQ"
    assert any(chunk["section_title"] == "Failed Payments" for chunk in chunks)


def test_upload_rejects_disallowed_file_type(client: TestClient) -> None:
    auth_data = register_user(client)

    response = upload_document(
        client,
        auth_data["access_token"],
        "malware.exe",
        b"not allowed",
        content_type="application/octet-stream",
    )

    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "KNOWLEDGE_FILE_TYPE_NOT_ALLOWED"


def test_upload_rejects_files_larger_than_configured_limit(client: TestClient) -> None:
    auth_data = register_user(client)
    oversized_content = b"x" * (1024 * 1024 + 1)

    response = upload_document(
        client,
        auth_data["access_token"],
        "large.txt",
        oversized_content,
    )

    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "KNOWLEDGE_FILE_TOO_LARGE"


def test_upload_rejects_duplicate_content_for_same_user(client: TestClient) -> None:
    auth_data = register_user(client)
    content = b"One source of truth for duplicate upload detection."

    first_response = upload_document(
        client,
        auth_data["access_token"],
        "first.txt",
        content,
    )
    assert first_response.status_code == 201

    duplicate_response = upload_document(
        client,
        auth_data["access_token"],
        "second-name.txt",
        content,
    )

    assert duplicate_response.status_code == 409
    body = duplicate_response.json()
    assert body["success"] is False
    assert body["code"] == "KNOWLEDGE_DOCUMENT_DUPLICATE"
    duplicate_document = body["data"]["document"]
    assert duplicate_document["uuid"] == first_response.json()["data"]["document"]["uuid"]
    assert duplicate_document["original_filename"] == "first.txt"


def test_duplicate_hash_is_scoped_to_current_user(client: TestClient) -> None:
    first_user = register_user(client, email="kb-owner@example.com")
    second_user = register_user(client, email="kb-other@example.com")
    content = b"The same public FAQ can be uploaded by separate tenants."

    first_response = upload_document(
        client,
        first_user["access_token"],
        "shared.txt",
        content,
    )
    second_response = upload_document(
        client,
        second_user["access_token"],
        "shared.txt",
        content,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert (
        first_response.json()["data"]["document"]["uuid"]
        != second_response.json()["data"]["document"]["uuid"]
    )


def test_delete_document_requires_authentication(client: TestClient) -> None:
    response = client.delete("/api/v1/knowledge/documents/not-authenticated")

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_delete_document_requires_admin_role(client: TestClient) -> None:
    customer = register_user(client, email="delete-customer@example.com")
    upload_response = upload_document(
        client,
        customer["access_token"],
        "customer-doc.txt",
        b"Customer uploaded this document.",
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    response = delete_document(
        client,
        customer["access_token"],
        document_uuid,
    )

    assert response.status_code == 403
    assert response.json()["code"] == "PERMISSION_DENIED"


def test_admin_delete_soft_deletes_and_allows_reupload(
    client: TestClient,
) -> None:
    admin = register_admin_user(client, email="delete-admin@example.com")
    owner = register_user(client, email="delete-owner@example.com")
    content = b"Deleted content can be reuploaded by the same owner."
    upload_response = upload_document(
        client,
        owner["access_token"],
        "delete-me.txt",
        content,
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    delete_response = delete_document(
        client,
        admin["access_token"],
        document_uuid,
    )
    reupload_response = upload_document(
        client,
        owner["access_token"],
        "delete-me-again.txt",
        content,
    )
    repeat_delete_response = delete_document(
        client,
        admin["access_token"],
        document_uuid,
    )

    assert delete_response.status_code == 200
    body = delete_response.json()
    assert body["success"] is True
    deleted_document = body["data"]["document"]
    assert deleted_document["uuid"] == document_uuid
    assert deleted_document["status"] == "ready"
    assert len(deleted_document["chunks"]) == deleted_document["chunk_count"]
    assert reupload_response.status_code == 201
    assert repeat_delete_response.status_code == 404
    assert repeat_delete_response.json()["code"] == "KNOWLEDGE_DOCUMENT_NOT_FOUND"


def test_admin_can_delete_any_users_document(client: TestClient) -> None:
    admin = register_admin_user(client, email="admin-delete-any@example.com")
    owner = register_user(client, email="delete-target@example.com")
    upload_response = upload_document(
        client,
        owner["access_token"],
        "target.txt",
        b"Target document for admin deletion.",
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    response = delete_document(
        client,
        admin["access_token"],
        document_uuid,
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["document"]["uuid"] == document_uuid


def test_vector_delete_failure_leaves_document_active(client: TestClient) -> None:
    admin = register_admin_user(client, email="admin-vector-failure@example.com")
    owner = register_user(client, email="owner-vector-failure@example.com")

    from app.api.deps import get_app_settings, get_db_session, get_knowledge_service

    failing_store = FailingDeleteVectorStore(collection_name="delete-failure-test")

    def override_knowledge_service(
        session: AsyncSession = Depends(get_db_session),
        settings: Settings = Depends(get_app_settings),
    ) -> KnowledgeService:
        return KnowledgeService(
            session=session,
            settings=settings,
            vector_store=failing_store,
        )

    client.app.dependency_overrides[get_knowledge_service] = override_knowledge_service
    content = b"Vector deletion failure must not soft-delete this document."
    upload_response = upload_document(
        client,
        owner["access_token"],
        "delete-vector-failure.txt",
        content,
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    delete_response = delete_document(
        client,
        admin["access_token"],
        document_uuid,
    )
    duplicate_response = upload_document(
        client,
        owner["access_token"],
        "delete-vector-failure-again.txt",
        content,
    )

    assert delete_response.status_code == 503
    assert delete_response.json()["code"] == "SERVICE_UNAVAILABLE"
    assert duplicate_response.status_code == 409
    assert duplicate_response.json()["code"] == "KNOWLEDGE_DOCUMENT_DUPLICATE"


def test_deleted_document_vectors_are_not_returned_to_chat(client: TestClient) -> None:
    admin = register_admin_user(client, email="admin-retrieval@example.com")
    owner = register_user(client, email="owner-retrieval@example.com")
    upload_response = upload_document(
        client,
        owner["access_token"],
        "obsolete-refund-policy.txt",
        (
            b"Obsolete refund policy. Customers can request a secret refund code "
            b"called DELETE-ME-REFUND-CODE."
        ),
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]
    delete_response = delete_document(
        client,
        admin["access_token"],
        document_uuid,
    )
    session_response = client.post(
        "/api/v1/sessions",
        headers=auth_headers(owner["access_token"]),
        json={"title": "Deleted knowledge check"},
    )
    session_uuid = session_response.json()["data"]["session"]["uuid"]

    chat_response = client.post(
        f"/api/v1/sessions/{session_uuid}/chat",
        headers=auth_headers(owner["access_token"]),
        json={"content": "What is DELETE-ME-REFUND-CODE?"},
    )

    assert delete_response.status_code == 200
    assert chat_response.status_code == 201
    assistant = chat_response.json()["data"]["turn"]["assistant_message"]
    assert assistant["citations"] == []


def test_upload_invalid_pdf_marks_document_failed_and_returns_parse_error(
    client: TestClient,
) -> None:
    auth_data = register_user(client)

    response = upload_document(
        client,
        auth_data["access_token"],
        "broken.pdf",
        b"this is not a real pdf",
        content_type="application/pdf",
    )

    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "KNOWLEDGE_PARSE_FAILED"
    document = body["data"]["document"]
    assert document["original_filename"] == "broken.pdf"
    assert document["status"] == "failed"
    assert document["chunk_count"] == 0
    assert document["error_message"]


class FailingEmbeddingClient:
    """Test double that fails before vector writes are attempted."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("embedding dependency is unavailable")


class FailingVectorStore:
    """Test double that fails while indexing already embedded chunks."""

    async def upsert_chunks(
        self,
        *,
        document: object,
        chunks: list[object],
        embeddings: list[list[float]],
    ) -> list[str]:
        raise RuntimeError("vector dependency is unavailable")


class FailingDeleteVectorStore:
    """Test double that indexes normally but fails during vector deletion."""

    def __init__(self, collection_name: str) -> None:
        from app.ai.vector_store.memory import InMemoryVectorStore

        self.inner = InMemoryVectorStore(collection_name=collection_name)

    async def upsert_chunks(
        self,
        *,
        document: object,
        chunks: list[object],
        embeddings: list[list[float]],
    ) -> list[str]:
        return await self.inner.upsert_chunks(
            document=document,
            chunks=chunks,
            embeddings=embeddings,
        )

    async def query_chunks(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
        user_id: int | None = None,
    ) -> list[object]:
        return await self.inner.query_chunks(
            query_embedding=query_embedding,
            top_k=top_k,
            user_id=user_id,
        )

    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        raise RuntimeError("vector delete dependency is unavailable")


class CountingEmbeddingClient:
    """Test double that records how many texts were embedded."""

    def __init__(self) -> None:
        self.text_count = 0

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.text_count += len(texts)
        return [[1.0, 0.0, 0.0] for _ in texts]


def test_in_memory_vector_store_deletes_requested_vectors() -> None:
    async def exercise() -> list[str]:
        from app.ai.vector_store.memory import InMemoryVectorStore

        store = InMemoryVectorStore(collection_name="delete-vector-test")
        document = SimpleNamespace(uuid="delete-doc", uploaded_by=456)
        chunks = [
            SimpleNamespace(uuid="chunk-one", content="Refunds are available."),
            SimpleNamespace(uuid="chunk-two", content="Shipping takes three days."),
        ]
        vector_ids = await store.upsert_chunks(
            document=document,
            chunks=chunks,
            embeddings=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
        )

        await store.delete_vectors(vector_ids=[vector_ids[0]])

        hits = await store.query_chunks(
            query_embedding=[1.0, 0.0, 0.0],
            top_k=10,
            user_id=456,
        )
        return [hit.vector_id for hit in hits]

    remaining_vector_ids = asyncio.run(exercise())

    assert "knowledge:delete-doc:chunk-one" not in remaining_vector_ids
    assert "knowledge:delete-doc:chunk-two" in remaining_vector_ids


def test_chroma_vector_store_delete_vectors_passes_requested_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.ai.vector_store.chroma import ChromaVectorStore

    deleted_vector_ids: list[list[str]] = []

    class FakeCollection:
        def delete(self, *, ids: list[str]) -> None:
            deleted_vector_ids.append(list(ids))

    class FakeHttpClient:
        def __init__(self, *, host: str, port: int) -> None:
            self.host = host
            self.port = port

        def get_or_create_collection(self, *, name: str) -> FakeCollection:
            return FakeCollection()

    fake_chromadb = types.ModuleType("chromadb")
    fake_chromadb.HttpClient = FakeHttpClient
    monkeypatch.setitem(sys.modules, "chromadb", fake_chromadb)

    async def exercise() -> None:
        store = ChromaVectorStore(
            host="localhost",
            port=8000,
            collection_name="delete-vector-test",
        )
        await store.delete_vectors(vector_ids=["vector-1", "vector-2"])

    asyncio.run(exercise())

    assert deleted_vector_ids == [["vector-1", "vector-2"]]


def test_duplicate_upload_does_not_embed_again(client: TestClient) -> None:
    auth_data = register_user(client, email="duplicate-embedding@example.com")
    embedding_client = CountingEmbeddingClient()

    from app.ai.vector_store.memory import InMemoryVectorStore
    from app.api.deps import get_app_settings, get_db_session, get_knowledge_service

    def override_knowledge_service(
        session: AsyncSession = Depends(get_db_session),
        settings: Settings = Depends(get_app_settings),
    ) -> KnowledgeService:
        return KnowledgeService(
            session=session,
            settings=settings,
            embedding_client=embedding_client,
            vector_store=InMemoryVectorStore(
                collection_name=settings.chroma_collection_name,
            ),
        )

    client.app.dependency_overrides[get_knowledge_service] = override_knowledge_service
    content = b"Duplicate uploads should not pay the embedding cost twice."

    first_response = upload_document(
        client,
        auth_data["access_token"],
        "first.txt",
        content,
    )
    embedded_after_first_upload = embedding_client.text_count
    duplicate_response = upload_document(
        client,
        auth_data["access_token"],
        "second.txt",
        content,
    )

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 409
    assert embedded_after_first_upload >= 1
    assert embedding_client.text_count == embedded_after_first_upload


def test_embedding_failure_marks_document_failed_and_returns_service_unavailable(
    client: TestClient,
) -> None:
    auth_data = register_user(client, email="embedding-failure@example.com")

    from app.api.deps import get_app_settings, get_db_session, get_knowledge_service

    def override_knowledge_service(
        session: AsyncSession = Depends(get_db_session),
        settings: Settings = Depends(get_app_settings),
    ) -> KnowledgeService:
        return KnowledgeService(
            session=session,
            settings=settings,
            embedding_client=FailingEmbeddingClient(),
        )

    client.app.dependency_overrides[get_knowledge_service] = override_knowledge_service

    response = upload_document(
        client,
        auth_data["access_token"],
        "embedding-failure.txt",
        b"Embedding failures should leave an auditable failed document.",
    )

    assert response.status_code == 503
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "SERVICE_UNAVAILABLE"
    document = body["data"]["document"]
    assert document["status"] == "failed"
    assert document["chunk_count"] >= 1
    assert "embedding" in document["error_message"].lower()


def test_vector_store_failure_marks_document_failed_and_returns_service_unavailable(
    client: TestClient,
) -> None:
    auth_data = register_user(client, email="vector-failure@example.com")

    from app.ai.embeddings.deterministic import DeterministicEmbeddingClient
    from app.api.deps import get_app_settings, get_db_session, get_knowledge_service

    def override_knowledge_service(
        session: AsyncSession = Depends(get_db_session),
        settings: Settings = Depends(get_app_settings),
    ) -> KnowledgeService:
        return KnowledgeService(
            session=session,
            settings=settings,
            embedding_client=DeterministicEmbeddingClient(
                model_name=settings.embedding_model,
            ),
            vector_store=FailingVectorStore(),
        )

    client.app.dependency_overrides[get_knowledge_service] = override_knowledge_service

    response = upload_document(
        client,
        auth_data["access_token"],
        "vector-failure.txt",
        b"Vector store failures should retain chunks but not mark ready.",
    )

    assert response.status_code == 503
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "SERVICE_UNAVAILABLE"
    document = body["data"]["document"]
    assert document["status"] == "failed"
    assert document["chunk_count"] >= 1
    assert "vector" in document["error_message"].lower()


# ---------------------------------------------------------------------------
# Document list
# ---------------------------------------------------------------------------


def test_list_documents_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/knowledge/documents")

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_list_documents_returns_user_only_documents(client: TestClient) -> None:
    owner = register_user(client, email="list-owner@example.com")
    other = register_user(client, email="list-other@example.com")
    upload_document(client, owner["access_token"], "owner-faq.txt", b"Owner FAQ content.")
    upload_document(client, other["access_token"], "other-faq.txt", b"Other FAQ content.")

    response = client.get(
        "/api/v1/knowledge/documents",
        headers=auth_headers(owner["access_token"]),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    documents = body["data"]["documents"]
    filenames = {doc["original_filename"] for doc in documents}
    assert "owner-faq.txt" in filenames
    assert "other-faq.txt" not in filenames


def test_list_documents_supports_pagination(client: TestClient) -> None:
    auth_data = register_user(client, email="list-pagination@example.com")
    for i in range(5):
        upload_document(
            client,
            auth_data["access_token"],
            f"doc-{i}.txt",
            f"Document number {i} content.".encode("utf-8"),
        )

    first_page = client.get(
        "/api/v1/knowledge/documents?offset=0&limit=2",
        headers=auth_headers(auth_data["access_token"]),
    )
    second_page = client.get(
        "/api/v1/knowledge/documents?offset=2&limit=2",
        headers=auth_headers(auth_data["access_token"]),
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    assert first_page.json()["data"]["total"] == 5
    assert len(first_page.json()["data"]["documents"]) == 2
    assert len(second_page.json()["data"]["documents"]) == 2
    first_uuids = {doc["uuid"] for doc in first_page.json()["data"]["documents"]}
    second_uuids = {doc["uuid"] for doc in second_page.json()["data"]["documents"]}
    assert first_uuids.isdisjoint(second_uuids)


def test_list_documents_excludes_deleted(client: TestClient) -> None:
    admin = register_admin_user(client, email="admin-list-deleted@example.com")
    owner = register_user(client, email="list-deleted@example.com")
    upload_response = upload_document(
        client,
        owner["access_token"],
        "keep.txt",
        b"Kept document.",
    )
    delete_response = upload_document(
        client,
        owner["access_token"],
        "remove.txt",
        b"Removed document.",
    )
    delete_uuid = delete_response.json()["data"]["document"]["uuid"]
    delete_document(client, admin["access_token"], delete_uuid)

    list_response = client.get(
        "/api/v1/knowledge/documents",
        headers=auth_headers(owner["access_token"]),
    )

    assert list_response.status_code == 200
    documents = list_response.json()["data"]["documents"]
    uuids = {doc["uuid"] for doc in documents}
    assert upload_response.json()["data"]["document"]["uuid"] in uuids
    assert delete_uuid not in uuids


# ---------------------------------------------------------------------------
# Document detail
# ---------------------------------------------------------------------------


def test_get_document_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/knowledge/documents/nonexistent-uuid")

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_get_document_returns_detail_with_chunks(client: TestClient) -> None:
    auth_data = register_user(client, email="detail-owner@example.com")
    content = b"Shipping policy. Free shipping on orders over $50. Delivered in 3-5 business days."
    upload_response = upload_document(
        client,
        auth_data["access_token"],
        "shipping.txt",
        content,
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    detail_response = client.get(
        f"/api/v1/knowledge/documents/{document_uuid}",
        headers=auth_headers(auth_data["access_token"]),
    )

    assert detail_response.status_code == 200
    body = detail_response.json()
    assert body["success"] is True
    document = body["data"]["document"]
    assert document["uuid"] == document_uuid
    assert document["original_filename"] == "shipping.txt"
    assert document["status"] == "ready"
    assert len(document["chunks"]) == document["chunk_count"]
    assert document["chunks"][0]["content"]


def test_get_document_cross_user_returns_404(client: TestClient) -> None:
    owner = register_user(client, email="detail-owner@example.com")
    intruder = register_user(client, email="detail-intruder@example.com")
    upload_response = upload_document(
        client,
        owner["access_token"],
        "private.txt",
        b"Private content.",
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    response = client.get(
        f"/api/v1/knowledge/documents/{document_uuid}",
        headers=auth_headers(intruder["access_token"]),
    )

    assert response.status_code == 404
    assert response.json()["code"] == "KNOWLEDGE_DOCUMENT_NOT_FOUND"


def test_get_document_deleted_returns_404(client: TestClient) -> None:
    admin = register_admin_user(client, email="admin-detail-deleted@example.com")
    owner = register_user(client, email="detail-deleted@example.com")
    upload_response = upload_document(
        client,
        owner["access_token"],
        "todelete.txt",
        b"Will be deleted.",
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]
    delete_document(client, admin["access_token"], document_uuid)

    response = client.get(
        f"/api/v1/knowledge/documents/{document_uuid}",
        headers=auth_headers(owner["access_token"]),
    )

    assert response.status_code == 404
    assert response.json()["code"] == "KNOWLEDGE_DOCUMENT_NOT_FOUND"


# ---------------------------------------------------------------------------
# Document status
# ---------------------------------------------------------------------------


def test_get_document_status_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/knowledge/documents/nonexistent-uuid/status")

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_get_document_status_returns_lightweight_payload(client: TestClient) -> None:
    auth_data = register_user(client, email="status-owner@example.com")
    upload_response = upload_document(
        client,
        auth_data["access_token"],
        "status-check.txt",
        b"Status check content.",
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    status_response = client.get(
        f"/api/v1/knowledge/documents/{document_uuid}/status",
        headers=auth_headers(auth_data["access_token"]),
    )

    assert status_response.status_code == 200
    body = status_response.json()
    assert body["success"] is True
    status_data = body["data"]
    assert status_data["uuid"] == document_uuid
    assert status_data["status"] == "ready"
    assert status_data["chunk_count"] >= 1
    assert status_data["processed_at"] is not None
    assert "chunks" not in status_data
    assert "original_filename" not in status_data


def test_get_document_status_cross_user_returns_404(client: TestClient) -> None:
    owner = register_user(client, email="status-owner@example.com")
    intruder = register_user(client, email="status-intruder@example.com")
    upload_response = upload_document(
        client,
        owner["access_token"],
        "status-private.txt",
        b"Private status.",
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    response = client.get(
        f"/api/v1/knowledge/documents/{document_uuid}/status",
        headers=auth_headers(intruder["access_token"]),
    )

    assert response.status_code == 404
    assert response.json()["code"] == "KNOWLEDGE_DOCUMENT_NOT_FOUND"
