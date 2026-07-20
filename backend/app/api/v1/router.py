from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_current_token_claims
from app.api.v1.endpoints import (
    admin,
    auth,
    feedback,
    health,
    knowledge,
    knowledge_base,
    sessions,
    users,
)
from app.schemas.response import ApiResponse

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(sessions.router)
api_router.include_router(knowledge.router)
api_router.include_router(knowledge_base.router)
api_router.include_router(feedback.router)
api_router.include_router(admin.router)


@api_router.get("/protected-check", response_model=ApiResponse[dict[str, Any]])
async def protected_check(
    request: Request,
    claims: dict[str, Any] = Depends(get_current_token_claims),
) -> ApiResponse[dict[str, Any]]:
    """Return token claims for middleware smoke checks."""

    return ApiResponse.success_response(
        data={
            "subject": claims["sub"],
            "role": claims.get("role"),
        },
        trace_id=getattr(request.state, "trace_id", None),
    )
