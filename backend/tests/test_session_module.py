from __future__ import annotations

import json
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

TEST_JWT_SECRET = "session-module-test-secret-key-with-32-bytes"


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
        llm_model="test-api-llm",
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
            "full_name": "Session Tester",
        },
    )
    assert response.status_code == 201
    return response.json()["data"]


def create_session(
    client: TestClient,
    access_token: str,
    title: str | None = "Billing question",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/sessions",
        headers=auth_headers(access_token),
        json={"title": title, "channel": "web"},
    )
    assert response.status_code == 201
    return response.json()["data"]["session"]


def test_create_session_requires_authentication(client: TestClient) -> None:
    response = client.post(
        "/api/v1/sessions",
        json={"title": "Billing question", "channel": "web"},
    )

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_create_session_returns_owned_active_session(client: TestClient) -> None:
    auth_data = register_user(client)

    response = client.post(
        "/api/v1/sessions",
        headers=auth_headers(auth_data["access_token"]),
        json={"title": "Billing question", "channel": "web"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    session = body["data"]["session"]
    assert session["uuid"]
    assert session["title"] == "Billing question"
    assert session["channel"] == "web"
    assert session["status"] == "active"
    assert session["message_count"] == 0
    assert session["last_message_at"] is None


def test_list_sessions_returns_only_current_user_with_pagination(
    client: TestClient,
) -> None:
    first_user = register_user(client, email="first@example.com")
    second_user = register_user(client, email="second@example.com")

    first_token = first_user["access_token"]
    second_token = second_user["access_token"]
    create_session(client, first_token, title="Old session")
    create_session(client, first_token, title="New session")
    create_session(client, second_token, title="Other user session")

    response = client.get(
        "/api/v1/sessions?limit=1&offset=0",
        headers=auth_headers(first_token),
    )

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["total"] == 2
    assert payload["limit"] == 1
    assert payload["offset"] == 0
    assert len(payload["sessions"]) == 1
    assert payload["sessions"][0]["title"] == "New session"


def test_get_session_detail_rejects_cross_user_access(client: TestClient) -> None:
    owner = register_user(client, email="owner@example.com")
    intruder = register_user(client, email="intruder@example.com")
    session = create_session(client, owner["access_token"])

    response = client.get(
        f"/api/v1/sessions/{session['uuid']}",
        headers=auth_headers(intruder["access_token"]),
    )

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "SESSION_NOT_FOUND"


def test_append_message_persists_message_and_updates_session_timestamp(
    client: TestClient,
) -> None:
    auth_data = register_user(client)
    token = auth_data["access_token"]
    session = create_session(client, token)

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/messages",
        headers=auth_headers(token),
        json={"role": "user", "content": "I need help with invoice INV-100."},
    )

    assert response.status_code == 201
    message = response.json()["data"]["message"]
    assert message["uuid"]
    assert message["role"] == "user"
    assert message["content"] == "I need help with invoice INV-100."
    assert message["user_uuid"] == auth_data["user"]["uuid"]

    detail_response = client.get(
        f"/api/v1/sessions/{session['uuid']}",
        headers=auth_headers(token),
    )

    assert detail_response.status_code == 200
    detail = detail_response.json()["data"]
    assert detail["session"]["message_count"] == 1
    assert detail["session"]["last_message_at"] is not None
    assert len(detail["messages"]) == 1
    assert detail["messages"][0]["uuid"] == message["uuid"]


def test_append_message_validates_role_and_content(client: TestClient) -> None:
    auth_data = register_user(client)
    session = create_session(client, auth_data["access_token"])

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/messages",
        headers=auth_headers(auth_data["access_token"]),
        json={"role": "assistant", "content": ""},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "VALIDATION_ERROR"


def test_create_chat_turn_returns_user_and_assistant_messages(
    client: TestClient,
) -> None:
    auth_data = register_user(client, email="chat-api@example.com")
    token = auth_data["access_token"]
    session = create_session(client, token, title="Refund chat")

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/chat",
        headers=auth_headers(token),
        json={"content": "Can I get a refund?"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    turn = body["data"]["turn"]
    assert turn["user_message"]["role"] == "user"
    assert turn["user_message"]["content"] == "Can I get a refund?"
    assert turn["user_message"]["user_uuid"] == auth_data["user"]["uuid"]
    assert turn["assistant_message"]["role"] == "assistant"
    assert turn["assistant_message"]["content"]
    assert turn["assistant_message"]["user_uuid"] is None
    assert turn["assistant_message"]["model_name"]

    detail_response = client.get(
        f"/api/v1/sessions/{session['uuid']}",
        headers=auth_headers(token),
    )

    assert detail_response.status_code == 200
    detail = detail_response.json()["data"]
    assert detail["session"]["message_count"] == 2
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]

    usage_response = client.get(
        "/api/v1/users/me/daily-usage",
        headers=auth_headers(token),
    )
    assert usage_response.status_code == 200
    usage = usage_response.json()["data"]["usage"]
    assert usage["message_count"] == 1
    assert usage["assistant_message_count"] == 1
    assert usage["llm_request_count"] == 1
    assert usage["prompt_tokens"] > 0
    assert usage["completion_tokens"] > 0


def test_create_chat_turn_validates_blank_content(client: TestClient) -> None:
    auth_data = register_user(client, email="blank-chat-api@example.com")
    session = create_session(client, auth_data["access_token"])

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/chat",
        headers=auth_headers(auth_data["access_token"]),
        json={"content": "   "},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "VALIDATION_ERROR"


def test_create_chat_turn_rejects_question_over_500_characters(
    client: TestClient,
) -> None:
    auth_data = register_user(client, email="long-chat-api@example.com")
    session = create_session(client, auth_data["access_token"])

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/chat",
        headers=auth_headers(auth_data["access_token"]),
        json={"content": "a" * 501},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "VALIDATION_ERROR"


def parse_sse_events(text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for block in text.strip().split("\n\n"):
        if not block:
            continue
        event_name = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ")
            if line.startswith("data: "):
                data = line.removeprefix("data: ")
        events.append({"event": event_name, "data": json.loads(data)})
    return events


def test_stream_chat_turn_returns_sse_events_and_persists_messages(
    client: TestClient,
) -> None:
    auth_data = register_user(client, email="stream-chat-api@example.com")
    token = auth_data["access_token"]
    session = create_session(client, token, title="Streaming refund chat")

    with client.stream(
        "POST",
        f"/api/v1/sessions/{session['uuid']}/chat/stream",
        headers=auth_headers(token),
        json={"content": "Can I get a refund?"},
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        events = parse_sse_events(response.read().decode("utf-8"))

    event_names = [event["event"] for event in events]
    assert event_names[0] == "metadata"
    assert "delta" in event_names
    assert event_names[-1] == "done"
    assert events[0]["data"]["user_message_uuid"]
    assert events[0]["data"]["model_name"] == "test-api-llm"
    streamed_text = "".join(
        event["data"]["content"] for event in events if event["event"] == "delta"
    )
    assert "Can I get a refund?" in streamed_text
    assert events[-1]["data"]["assistant_message_uuid"]
    assert events[-1]["data"]["finish_reason"] == "stop"

    detail_response = client.get(
        f"/api/v1/sessions/{session['uuid']}",
        headers=auth_headers(token),
    )

    assert detail_response.status_code == 200
    detail = detail_response.json()["data"]
    assert detail["session"]["message_count"] == 2
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][1]["content"] == streamed_text
    assert detail["messages"][1]["model_name"] == "test-api-llm"


def test_stream_chat_turn_requires_authentication(client: TestClient) -> None:
    response = client.post(
        "/api/v1/sessions/missing-session/chat/stream",
        json={"content": "Can I get a refund?"},
    )

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_stream_chat_turn_rejects_cross_user_session_before_streaming(
    client: TestClient,
) -> None:
    owner = register_user(client, email="stream-owner@example.com")
    intruder = register_user(client, email="stream-intruder@example.com")
    session = create_session(client, owner["access_token"])

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/chat/stream",
        headers=auth_headers(intruder["access_token"]),
        json={"content": "Can I see this?"},
    )

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "SESSION_NOT_FOUND"


def test_stream_chat_turn_validates_blank_content(client: TestClient) -> None:
    auth_data = register_user(client, email="blank-stream-chat-api@example.com")
    session = create_session(client, auth_data["access_token"])

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/chat/stream",
        headers=auth_headers(auth_data["access_token"]),
        json={"content": "   "},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "VALIDATION_ERROR"


def test_stream_chat_turn_rejects_question_over_500_characters(
    client: TestClient,
) -> None:
    auth_data = register_user(client, email="long-stream-chat-api@example.com")
    session = create_session(client, auth_data["access_token"])

    response = client.post(
        f"/api/v1/sessions/{session['uuid']}/chat/stream",
        headers=auth_headers(auth_data["access_token"]),
        json={"content": "a" * 501},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "VALIDATION_ERROR"
