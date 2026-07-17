from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any

import bcrypt
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError

from app.core.config import Settings
from app.core.exceptions import AuthenticationRequired


TokenClaims = dict[str, Any]
BCRYPT_SHA256_PREFIX = "bcrypt_sha256$"


def _bcrypt_secret(password: str) -> bytes:
    """Return a fixed-length secret suitable for bcrypt."""

    return sha256(password.encode("utf-8")).hexdigest().encode("ascii")


def hash_password(password: str) -> str:
    """Return a secure hash for a plain-text password."""

    password_hash = bcrypt.hashpw(_bcrypt_secret(password), bcrypt.gensalt())
    return f"{BCRYPT_SHA256_PREFIX}{password_hash.decode('ascii')}"


def verify_password(password: str, password_hash: str) -> bool:
    """Return whether a plain-text password matches a stored hash."""

    if not password_hash.startswith(BCRYPT_SHA256_PREFIX):
        return False
    stored_hash = password_hash.removeprefix(BCRYPT_SHA256_PREFIX).encode("ascii")
    return bcrypt.checkpw(_bcrypt_secret(password), stored_hash)


def create_access_token(
    subject: str,
    settings: Settings,
    additional_claims: dict[str, Any] | None = None,
) -> tuple[str, int]:
    """Create a signed JWT access token and return it with lifetime seconds."""

    now = datetime.now(tz=UTC)
    expires_delta = timedelta(minutes=settings.jwt_access_token_expire_minutes)
    expires_at = now + expires_delta
    claims: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    if additional_claims:
        claims.update(additional_claims)

    token = jwt.encode(
        claims,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str, settings: Settings) -> TokenClaims:
    """Decode and validate a JWT access token."""

    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except ExpiredSignatureError as exc:
        raise AuthenticationRequired("Authentication token has expired.") from exc
    except InvalidTokenError as exc:
        raise AuthenticationRequired("Authentication token is invalid.") from exc

    if not claims.get("sub"):
        raise AuthenticationRequired("Authentication token subject is missing.")
    return claims


def extract_bearer_token(authorization_header: str | None) -> str:
    """Extract the bearer token from the Authorization header."""

    if not authorization_header:
        raise AuthenticationRequired()

    scheme, _, token = authorization_header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AuthenticationRequired("Authorization header must use Bearer token.")
    return token
