from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_admin_service, get_current_admin_user
from app.models.user import User
from app.schemas.admin import (
    AdminFeedbackStatsResponse,
    AdminSessionDetailPayload,
    AdminSessionListPayload,
    AdminUsageStatsResponse,
)
from app.schemas.response import ApiResponse
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get(
    "/sessions",
    response_model=ApiResponse[AdminSessionListPayload],
)
async def list_sessions(
    request: Request,
    _admin: Annotated[User, Depends(get_current_admin_user)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[AdminSessionListPayload]:
    """List all user sessions with owner info (admin only)."""

    data = await admin_service.list_sessions(
        offset=offset,
        limit=limit,
    )
    return ApiResponse.success_response(
        message="Admin sessions retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )


@router.get(
    "/sessions/{session_uuid}",
    response_model=ApiResponse[AdminSessionDetailPayload],
)
async def get_session_detail(
    session_uuid: str,
    request: Request,
    _admin: Annotated[User, Depends(get_current_admin_user)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
) -> ApiResponse[AdminSessionDetailPayload]:
    """Retrieve any session detail with messages (admin only)."""

    data = await admin_service.get_session_detail(
        session_uuid=session_uuid,
    )
    return ApiResponse.success_response(
        message="Admin session detail retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )


@router.get(
    "/feedback/stats",
    response_model=ApiResponse[AdminFeedbackStatsResponse],
)
async def get_feedback_stats(
    request: Request,
    _admin: Annotated[User, Depends(get_current_admin_user)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
) -> ApiResponse[AdminFeedbackStatsResponse]:
    """Return aggregate feedback statistics (admin only)."""

    data = await admin_service.get_feedback_statistics()
    return ApiResponse.success_response(
        message="Feedback statistics retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )


@router.get(
    "/usage",
    response_model=ApiResponse[AdminUsageStatsResponse],
)
async def get_usage_stats(
    request: Request,
    _admin: Annotated[User, Depends(get_current_admin_user)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
) -> ApiResponse[AdminUsageStatsResponse]:
    """Return aggregate daily usage metrics (admin only)."""

    data = await admin_service.get_usage_statistics(
        from_date=from_date,
        to_date=to_date,
    )
    return ApiResponse.success_response(
        message="Usage statistics retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )
