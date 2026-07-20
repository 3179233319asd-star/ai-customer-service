from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from starlette.responses import StreamingResponse

from app.api.deps import get_admin_service, get_current_admin_user
from app.models.user import User
from app.schemas.admin import (
    AdminDailyUsageResponse,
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
    q: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, pattern="^(active|closed|archived)$"),
    min_rating: int | None = Query(default=None, ge=1, le=5),
    sort: str = Query(
        default="last_message_at",
        pattern="^(last_message_at|created_at|message_count|average_rating)$",
    ),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
) -> ApiResponse[AdminSessionListPayload]:
    """List all user sessions with owner info (admin only)."""

    data = await admin_service.list_sessions(
        offset=offset,
        limit=limit,
        q=q,
        status=status,
        min_rating=min_rating,
        sort=sort,
        order=order,
    )
    return ApiResponse.success_response(
        message="Admin sessions retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )


@router.get(
    "/sessions/export",
)
async def export_sessions_csv(
    request: Request,
    _admin: Annotated[User, Depends(get_current_admin_user)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
) -> StreamingResponse:
    """Export all session records as a CSV file (admin only)."""

    csv_content = await admin_service.export_sessions_csv()
    filename = f"sessions_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([csv_content]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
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


@router.get(
    "/usage/daily",
    response_model=ApiResponse[AdminDailyUsageResponse],
)
async def get_daily_usage(
    request: Request,
    _admin: Annotated[User, Depends(get_current_admin_user)],
    admin_service: Annotated[AdminService, Depends(get_admin_service)],
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
) -> ApiResponse[AdminDailyUsageResponse]:
    """Return daily usage breakdown for chart rendering (admin only)."""

    data = await admin_service.get_daily_breakdown(
        from_date=from_date,
        to_date=to_date,
    )
    return ApiResponse.success_response(
        message="Daily usage breakdown retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )
