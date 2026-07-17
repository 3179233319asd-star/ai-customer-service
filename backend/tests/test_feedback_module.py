from __future__ import annotations

from collections.abc import AsyncGenerator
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

TEST_JWT_SECRET = "feedback-module-test-secret-key-with-32-bytes"


@pytest.fixture()
def client() -> TestClient:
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
        embedding_provider="deterministic",
        vector_store_provider="memory",
        llm_provider="deterministic",
        llm_model="test-feedback-llm",
    )
    app = create_app(settings)
    app.dependency_overrides[get_db_session] = override_get_db_session

    async def create_schema() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def dispose() -> None:
        await engine.dispose()

    import asyncio

    asyncio.run(create_schema())
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        asyncio.run(dispose())


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def register_user(client: TestClient, email: str) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass123!",
            "full_name": "Feedback Tester",
        },
    )
    assert response.status_code == 201
    return response.json()["data"]


def create_session(client: TestClient, access_token: str) -> dict[str, Any]:
    response = client.post(
        "/api/v1/sessions",
        headers=auth_headers(access_token),
        json={"title": "Feedback chat", "channel": "web"},
    )
    assert response.status_code == 201
    return response.json()["data"]["session"]


def create_chat_turn(
    client: TestClient,
    access_token: str,
    session_uuid: str,
) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/sessions/{session_uuid}/chat",
        headers=auth_headers(access_token),
        json={"content": "Can I get a refund?"},
    )
    assert response.status_code == 201
    return response.json()["data"]["turn"]


def test_create_message_feedback_for_owned_assistant_message(
    client: TestClient,
) -> None:
    auth_data = register_user(client, "feedback-owner@example.com")
    token = auth_data["access_token"]
    session = create_session(client, token)
    turn = create_chat_turn(client, token, session["uuid"])
    assistant_uuid = turn["assistant_message"]["uuid"]

    response = client.post(
        f"/api/v1/messages/{assistant_uuid}/feedback",
        headers=auth_headers(token),
        json={
            "rating": 5,
            "category": "helpful",
            "comment": "Clear and useful.",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    feedback = body["data"]["feedback"]
    assert feedback["uuid"]
    assert feedback["message_uuid"] == assistant_uuid
    assert feedback["rating"] == 5
    assert feedback["category"] == "helpful"
    assert feedback["comment"] == "Clear and useful."
    assert feedback["citation_id"] is None
    assert feedback["citation_snapshot"] is None


def test_create_feedback_rejects_cross_user_message(client: TestClient) -> None:
    owner = register_user(client, "feedback-message-owner@example.com")
    intruder = register_user(client, "feedback-intruder@example.com")
    session = create_session(client, owner["access_token"])
    turn = create_chat_turn(client, owner["access_token"], session["uuid"])
    assistant_uuid = turn["assistant_message"]["uuid"]

    response = client.post(
        f"/api/v1/messages/{assistant_uuid}/feedback",
        headers=auth_headers(intruder["access_token"]),
        json={"rating": 1, "category": "not_helpful"},
    )

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "MESSAGE_NOT_FOUND"


def test_create_feedback_rejects_duplicate_message_feedback(
    client: TestClient,
) -> None:
    auth_data = register_user(client, "feedback-duplicate@example.com")
    token = auth_data["access_token"]
    session = create_session(client, token)
    turn = create_chat_turn(client, token, session["uuid"])
    assistant_uuid = turn["assistant_message"]["uuid"]
    payload = {"rating": 4, "category": "helpful"}

    first = client.post(
        f"/api/v1/messages/{assistant_uuid}/feedback",
        headers=auth_headers(token),
        json=payload,
    )
    second = client.post(
        f"/api/v1/messages/{assistant_uuid}/feedback",
        headers=auth_headers(token),
        json=payload,
    )

    assert first.status_code == 201
    assert second.status_code == 409
    body = second.json()
    assert body["success"] is False
    assert body["code"] == "FEEDBACK_ALREADY_EXISTS"


def test_create_feedback_rejects_unknown_citation_id(client: TestClient) -> None:
    auth_data = register_user(client, "feedback-citation@example.com")
    token = auth_data["access_token"]
    session = create_session(client, token)
    turn = create_chat_turn(client, token, session["uuid"])
    assistant_uuid = turn["assistant_message"]["uuid"]

    response = client.post(
        f"/api/v1/messages/{assistant_uuid}/feedback",
        headers=auth_headers(token),
        json={
            "rating": 2,
            "category": "missing_citation",
            "citation_id": "C999",
        },
    )

    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "FEEDBACK_CITATION_NOT_FOUND"
