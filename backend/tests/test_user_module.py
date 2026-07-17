from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import jwt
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
from app.models.daily_usage import DailyUsage
from app.models.user import User

TEST_JWT_SECRET = "user-module-test-secret-key-with-32-bytes"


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
    full_name: str = "Ada Customer",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
        },
    )
    assert response.status_code == 201
    return response.json()["data"]


def login_user(
    client: TestClient,
    email: str = "customer@example.com",
    password: str = "StrongPass123!",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["data"]


def test_register_creates_customer_without_returning_password_hash(
    client: TestClient,
) -> None:
    data = register_user(client)

    assert data["user"]["email"] == "customer@example.com"
    assert data["user"]["full_name"] == "Ada Customer"
    assert data["user"]["role"] == "customer"
    assert data["user"]["status"] == "active"
    assert data["user"]["uuid"]
    assert "password_hash" not in data["user"]
    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 1800


def test_register_rejects_duplicate_email_case_insensitively(
    client: TestClient,
) -> None:
    register_user(client, email="customer@example.com")

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "CUSTOMER@example.com",
            "password": "StrongPass123!",
            "full_name": "Duplicate",
        },
    )

    assert response.status_code == 409
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "USER_ALREADY_EXISTS"


def test_login_returns_jwt_and_updates_profile_last_login(
    client: TestClient,
) -> None:
    register_user(client)

    login_data = login_user(client)
    claims = jwt.decode(
        login_data["access_token"],
        TEST_JWT_SECRET,
        algorithms=["HS256"],
    )
    assert claims["sub"] == login_data["user"]["uuid"]
    assert claims["role"] == "customer"

    profile_response = client.get(
        "/api/v1/users/me",
        headers=auth_headers(login_data["access_token"]),
    )

    assert profile_response.status_code == 200
    profile = profile_response.json()["data"]["user"]
    assert profile["email"] == "customer@example.com"
    assert profile["last_login_at"] is not None


def test_login_rejects_invalid_credentials_without_leaking_reason(
    client: TestClient,
) -> None:
    register_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "INVALID_CREDENTIALS"


def test_protected_profile_requires_active_database_user(
    client: TestClient,
) -> None:
    now = datetime.now(tz=UTC)
    token = jwt.encode(
        {
            "sub": "missing-user",
            "role": "customer",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )

    response = client.get("/api/v1/users/me", headers=auth_headers(token))

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_logout_acknowledges_stateless_jwt_logout(client: TestClient) -> None:
    register_user(client)
    login_data = login_user(client)

    response = client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(login_data["access_token"]),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"] == {
        "revoked": False,
        "message": "Discard the access token on the client.",
    }


def test_daily_usage_returns_zero_counters_when_no_usage_exists(
    client: TestClient,
) -> None:
    register_user(client)
    login_data = login_user(client)

    response = client.get(
        "/api/v1/users/me/daily-usage",
        headers=auth_headers(login_data["access_token"]),
    )

    assert response.status_code == 200
    usage = response.json()["data"]["usage"]
    assert usage["usage_date"] == date.today().isoformat()
    assert usage["message_count"] == 0
    assert usage["upload_count"] == 0
    assert usage["llm_request_count"] == 0


def test_register_validates_email_and_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "short",
            "full_name": "",
        },
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "VALIDATION_ERROR"
