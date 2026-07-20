from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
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

TEST_JWT_SECRET = "admin-module-test-secret-key-with-32-bytes"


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
        chroma_collection_name="test-admin",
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
    email: str = "customer@example.com",
    password: str = "StrongPass123!",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Admin Tester",
        },
    )
    assert response.status_code == 201
    return response.json()["data"]


def register_admin_user(
    client: TestClient,
    email: str = "admin@example.com",
    password: str = "StrongPass123!",
) -> dict[str, Any]:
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


# ---------------------------------------------------------------------------
# Session audit
# ---------------------------------------------------------------------------


def test_admin_sessions_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/admin/sessions")

    assert response.status_code == 401
    assert response.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_admin_sessions_requires_admin_role(client: TestClient) -> None:
    customer = register_user(client, email="audit-customer@example.com")

    response = client.get(
        "/api/v1/admin/sessions",
        headers=auth_headers(customer["access_token"]),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "PERMISSION_DENIED"


def test_admin_lists_all_users_sessions(client: TestClient) -> None:
    admin = register_admin_user(client, email="audit-admin@example.com")
    user_a = register_user(client, email="audit-a@example.com")
    user_b = register_user(client, email="audit-b@example.com")

    for user_token in [user_a["access_token"], user_b["access_token"]]:
        client.post(
            "/api/v1/sessions",
            headers=auth_headers(user_token),
            json={"title": "Test session"},
        )

    response = client.get(
        "/api/v1/admin/sessions",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["total"] == 2
    owner_emails = {s["owner"]["email"] for s in body["data"]["sessions"]}
    assert "audit-a@example.com" in owner_emails
    assert "audit-b@example.com" in owner_emails


def test_admin_session_detail_requires_admin(client: TestClient) -> None:
    customer = register_user(client, email="detail-audit-customer@example.com")
    session_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(customer["access_token"]),
        json={"title": "My session"},
    )
    session_uuid = session_resp.json()["data"]["session"]["uuid"]

    response = client.get(
        f"/api/v1/admin/sessions/{session_uuid}",
        headers=auth_headers(customer["access_token"]),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "PERMISSION_DENIED"


def test_admin_session_detail_includes_messages(client: TestClient) -> None:
    admin = register_admin_user(client, email="detail-admin@example.com")
    customer = register_user(client, email="detail-customer@example.com")
    session_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(customer["access_token"]),
        json={"title": "Audit target"},
    )
    session_uuid = session_resp.json()["data"]["session"]["uuid"]
    client.post(
        f"/api/v1/sessions/{session_uuid}/chat",
        headers=auth_headers(customer["access_token"]),
        json={"content": "What is the return policy?"},
    )

    response = client.get(
        f"/api/v1/admin/sessions/{session_uuid}",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["session"]["owner"]["email"] == "detail-customer@example.com"
    assert len(body["data"]["messages"]) >= 2
    roles = {m["role"] for m in body["data"]["messages"]}
    assert roles == {"user", "assistant"}


def test_admin_session_list_supports_pagination(client: TestClient) -> None:
    admin = register_admin_user(client, email="page-admin@example.com")
    user = register_user(client, email="page-user@example.com")
    for i in range(3):
        client.post(
            "/api/v1/sessions",
            headers=auth_headers(user["access_token"]),
            json={"title": f"Session {i}"},
        )

    first_page = client.get(
        "/api/v1/admin/sessions?offset=0&limit=2",
        headers=auth_headers(admin["access_token"]),
    )
    second_page = client.get(
        "/api/v1/admin/sessions?offset=2&limit=2",
        headers=auth_headers(admin["access_token"]),
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    assert first_page.json()["data"]["total"] == 3
    assert len(first_page.json()["data"]["sessions"]) == 2
    assert len(second_page.json()["data"]["sessions"]) == 1


def test_admin_session_list_supports_keyword_search(client: TestClient) -> None:
    admin = register_admin_user(client, email="search-admin@example.com")
    user = register_user(client, email="vip-customer@example.com")
    other = register_user(client, email="other-customer@example.com")
    client.post(
        "/api/v1/sessions",
        headers=auth_headers(user["access_token"]),
        json={"title": "Refund escalation"},
    )
    client.post(
        "/api/v1/sessions",
        headers=auth_headers(other["access_token"]),
        json={"title": "Shipping question"},
    )

    response = client.get(
        "/api/v1/admin/sessions?q=refund",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["sessions"][0]["title"] == "Refund escalation"


def test_admin_session_list_supports_status_filter(client: TestClient) -> None:
    admin = register_admin_user(client, email="status-admin@example.com")
    user = register_user(client, email="status-user@example.com")
    active_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user["access_token"]),
        json={"title": "Active session"},
    )
    closed_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user["access_token"]),
        json={"title": "Closed session"},
    )
    closed_uuid = closed_resp.json()["data"]["session"]["uuid"]

    async def close_session() -> None:
        from sqlalchemy import update

        from app.api.deps import get_db_session as gds
        from app.models.session import ConversationSession

        override = client.app.dependency_overrides[gds]
        async for session in override():
            await session.execute(
                update(ConversationSession)
                .where(ConversationSession.uuid == closed_uuid)
                .values(status="closed")
            )
            await session.commit()
            break

    asyncio.run(close_session())
    assert active_resp.status_code == 201

    response = client.get(
        "/api/v1/admin/sessions?status=closed",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["sessions"][0]["title"] == "Closed session"


def test_admin_session_list_supports_message_count_sort(client: TestClient) -> None:
    admin = register_admin_user(client, email="sort-admin@example.com")
    user = register_user(client, email="sort-user@example.com")
    short_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user["access_token"]),
        json={"title": "Short"},
    )
    long_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user["access_token"]),
        json={"title": "Long"},
    )
    long_uuid = long_resp.json()["data"]["session"]["uuid"]
    client.post(
        f"/api/v1/sessions/{long_uuid}/chat",
        headers=auth_headers(user["access_token"]),
        json={"content": "Hello"},
    )
    assert short_resp.status_code == 201

    response = client.get(
        "/api/v1/admin/sessions?sort=message_count&order=desc",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    sessions = response.json()["data"]["sessions"]
    assert sessions[0]["title"] == "Long"
    assert sessions[0]["message_count"] > sessions[-1]["message_count"]


def test_admin_sessions_export_uses_readable_chinese_headers(client: TestClient) -> None:
    admin = register_admin_user(client, email="csv-admin@example.com")

    response = client.get(
        "/api/v1/admin/sessions/export",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    assert "会话UUID" in response.text
    assert "消息内容" in response.text


# ---------------------------------------------------------------------------
# Feedback statistics
# ---------------------------------------------------------------------------


def test_admin_feedback_stats_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/admin/feedback/stats")

    assert response.status_code == 401
    assert response.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_admin_feedback_stats_requires_admin_role(client: TestClient) -> None:
    customer = register_user(client, email="stats-customer@example.com")

    response = client.get(
        "/api/v1/admin/feedback/stats",
        headers=auth_headers(customer["access_token"]),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "PERMISSION_DENIED"


def test_admin_feedback_stats_aggregates_correctly(client: TestClient) -> None:
    admin = register_admin_user(client, email="stats-admin@example.com")
    user_a = register_user(client, email="stats-a@example.com")

    session_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user_a["access_token"]),
        json={"title": "Feedback session"},
    )
    session_uuid = session_resp.json()["data"]["session"]["uuid"]
    chat_resp = client.post(
        f"/api/v1/sessions/{session_uuid}/chat",
        headers=auth_headers(user_a["access_token"]),
        json={"content": "Help me."},
    )
    message_uuid = chat_resp.json()["data"]["turn"]["assistant_message"]["uuid"]

    client.post(
        f"/api/v1/messages/{message_uuid}/feedback",
        headers=auth_headers(user_a["access_token"]),
        json={"rating": 5, "category": "helpful"},
    )
    # Submit feedback from a different user on a different message
    session_resp2 = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user_a["access_token"]),
        json={"title": "Second feedback session"},
    )
    session_uuid2 = session_resp2.json()["data"]["session"]["uuid"]
    chat_resp2 = client.post(
        f"/api/v1/sessions/{session_uuid2}/chat",
        headers=auth_headers(user_a["access_token"]),
        json={"content": "Any tips?"},
    )
    message_uuid2 = chat_resp2.json()["data"]["turn"]["assistant_message"]["uuid"]
    client.post(
        f"/api/v1/messages/{message_uuid2}/feedback",
        headers=auth_headers(user_a["access_token"]),
        json={"rating": 3, "category": "other"},
    )

    response = client.get(
        "/api/v1/admin/feedback/stats",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    body = response.json()
    stats = body["data"]
    assert stats["total"] == 2
    assert stats["average_rating"] == 4.0
    assert stats["category_counts"]["helpful"] == 1
    assert stats["category_counts"]["other"] == 1


def test_admin_feedback_stats_returns_zero_when_empty(client: TestClient) -> None:
    admin = register_admin_user(client, email="empty-stats-admin@example.com")

    response = client.get(
        "/api/v1/admin/feedback/stats",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    body = response.json()
    stats = body["data"]
    assert stats["total"] == 0
    assert stats["average_rating"] is None
    assert stats["rating_distribution"] == {}
    assert stats["category_counts"] == {}


# ---------------------------------------------------------------------------
# Usage statistics
# ---------------------------------------------------------------------------


def test_admin_usage_stats_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/admin/usage")

    assert response.status_code == 401
    assert response.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_admin_usage_stats_requires_admin_role(client: TestClient) -> None:
    customer = register_user(client, email="usage-customer@example.com")

    response = client.get(
        "/api/v1/admin/usage",
        headers=auth_headers(customer["access_token"]),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "PERMISSION_DENIED"


def test_admin_usage_stats_aggregates_correctly(client: TestClient) -> None:
    admin = register_admin_user(client, email="usage-admin@example.com")
    user = register_user(client, email="usage-user@example.com")
    session_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user["access_token"]),
        json={"title": "Usage session"},
    )
    session_uuid = session_resp.json()["data"]["session"]["uuid"]
    client.post(
        f"/api/v1/sessions/{session_uuid}/chat",
        headers=auth_headers(user["access_token"]),
        json={"content": "Hello!"},
    )

    response = client.get(
        "/api/v1/admin/usage",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    stats = response.json()["data"]
    assert stats["unique_users"] == 1
    assert stats["message_count"] >= 1
    assert stats["assistant_message_count"] >= 1
    assert stats["llm_request_count"] >= 1
    assert stats["prompt_tokens"] >= 0


def test_admin_usage_stats_supports_date_filter(client: TestClient) -> None:
    admin = register_admin_user(client, email="date-admin@example.com")
    user = register_user(client, email="date-user@example.com")
    session_resp = client.post(
        "/api/v1/sessions",
        headers=auth_headers(user["access_token"]),
        json={"title": "Date session"},
    )
    session_uuid = session_resp.json()["data"]["session"]["uuid"]
    client.post(
        f"/api/v1/sessions/{session_uuid}/chat",
        headers=auth_headers(user["access_token"]),
        json={"content": "Hi!"},
    )

    today = __import__("datetime").date.today()
    response = client.get(
        f"/api/v1/admin/usage?from_date={today.isoformat()}&to_date={today.isoformat()}",
        headers=auth_headers(admin["access_token"]),
    )

    assert response.status_code == 200
    stats = response.json()["data"]
    assert stats["unique_users"] == 1
    assert stats["message_count"] >= 1
