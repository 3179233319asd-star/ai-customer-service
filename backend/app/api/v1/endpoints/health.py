from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.db.session import check_database_connection
from app.schemas.response import ApiResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=ApiResponse[dict[str, Any]])
async def health_check(request: Request) -> ApiResponse[dict[str, Any]]:
    """Return application and dependency health status."""

    settings = get_settings()
    database_available = await check_database_connection()
    status = "healthy" if database_available else "degraded"

    return ApiResponse.success_response(
        message="Service health checked.",
        trace_id=getattr(request.state, "trace_id", None),
        data={
            "status": status,
            "application": {
                "name": settings.app_name,
                "environment": settings.app_env,
                "debug": settings.app_debug,
            },
            "database": {
                "status": "healthy" if database_available else "unavailable",
            },
        },
    )
