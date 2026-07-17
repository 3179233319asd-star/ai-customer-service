from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import Settings
from app.core.exceptions import AppException, app_exception_handler
from app.core.security import decode_access_token, extract_bearer_token

logger = logging.getLogger(__name__)


class TraceMiddleware(BaseHTTPMiddleware):
    """Attach a trace id to each request and response."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        trace_id = request.headers.get("X-Trace-Id") or str(uuid4())
        request.state.trace_id = trace_id
        started_at = perf_counter()

        response = await call_next(request)
        response.headers["X-Trace-Id"] = trace_id

        elapsed_ms = round((perf_counter() - started_at) * 1000, 2)
        logger.info(
            "request completed",
            extra={"trace_id": trace_id, "elapsed_ms": elapsed_ms},
        )
        return response


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """Validate JWT bearer tokens for protected API routes."""

    def __init__(self, app: object, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if self._is_public_path(request.url.path):
            return await call_next(request)

        try:
            token = extract_bearer_token(request.headers.get("Authorization"))
            request.state.token_claims = decode_access_token(token, self.settings)
        except AppException as exc:
            return app_exception_handler(request, exc)

        return await call_next(request)

    def _is_public_path(self, path: str) -> bool:
        return any(
            path == public_path or path.startswith(f"{public_path}/")
            for public_path in self.settings.public_paths
        )
