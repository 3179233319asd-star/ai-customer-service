from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.response import ApiResponse

TEST_JWT_SECRET = "unit-test-secret-key-with-32-bytes-minimum"


def test_settings_builds_database_url_from_mysql_parts() -> None:
    settings = Settings(
        mysql_host="db.internal",
        mysql_port=3307,
        mysql_database="customer_service",
        mysql_user="service_user",
        mysql_password="secret",
        jwt_secret_key="unit-test-secret",
    )

    assert settings.database_url == (
        "mysql+asyncmy://service_user:secret@db.internal:3307/customer_service"
    )


def test_response_wrapper_serializes_success_payload() -> None:
    response = ApiResponse.success_response(
        data={"status": "ok"},
        message="Service is healthy",
        trace_id="trace-123",
    )

    assert response.model_dump() == {
        "success": True,
        "code": "OK",
        "message": "Service is healthy",
        "data": {"status": "ok"},
        "trace_id": "trace-123",
    }


def test_health_endpoint_uses_standard_response_wrapper() -> None:
    app = create_app(Settings(jwt_secret_key=TEST_JWT_SECRET))
    client = TestClient(app)

    result = client.get("/api/v1/health")

    assert result.status_code == 200
    body = result.json()
    assert body["success"] is True
    assert body["code"] == "OK"
    assert body["data"]["status"] in {"healthy", "degraded"}
    assert body["data"]["application"]["name"]
    assert "database" in body["data"]
    assert body["trace_id"]


def test_authentication_middleware_rejects_missing_token_on_protected_route() -> None:
    app = create_app(Settings(jwt_secret_key=TEST_JWT_SECRET))
    client = TestClient(app)

    result = client.get("/api/v1/protected-check")

    assert result.status_code == 401
    body = result.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"
    assert body["trace_id"]


def test_authentication_middleware_accepts_valid_bearer_token() -> None:
    app = create_app(Settings(jwt_secret_key=TEST_JWT_SECRET))
    client = TestClient(app)
    now = datetime.now(tz=UTC)
    token = jwt.encode(
        {
            "sub": "user-1",
            "role": "customer",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )

    result = client.get(
        "/api/v1/protected-check",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert result.status_code == 200
    body = result.json()
    assert body["success"] is True
    assert body["data"] == {"subject": "user-1", "role": "customer"}


@pytest.mark.parametrize(
    "path",
    [
        "/docs",
        "/openapi.json",
        "/api/v1/health",
    ],
)
def test_authentication_middleware_allows_public_paths(path: str) -> None:
    app = create_app(Settings(jwt_secret_key=TEST_JWT_SECRET))
    client = TestClient(app)

    result = client.get(path)

    assert result.status_code != 401
