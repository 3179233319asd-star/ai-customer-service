from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_current_user, get_user_service
from app.models.user import User
from app.schemas.response import ApiResponse
from app.schemas.user import (
    DailyUsagePayload,
    DailyUsageResponse,
    ProfileResponse,
    UserProfile,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=ApiResponse[ProfileResponse])
async def get_profile(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[ProfileResponse]:
    """Return the current authenticated user's profile."""

    return ApiResponse.success_response(
        message="User profile loaded.",
        trace_id=getattr(request.state, "trace_id", None),
        data=ProfileResponse(user=UserProfile.from_user(current_user)),
    )


@router.get("/me/daily-usage", response_model=ApiResponse[DailyUsagePayload])
async def get_daily_usage(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
    usage_date: date = Query(default_factory=date.today),
) -> ApiResponse[DailyUsagePayload]:
    """Return current user's daily usage counters for a date."""

    usage = await user_service.get_usage_for_date(
        user=current_user,
        usage_date=usage_date,
    )
    return ApiResponse.success_response(
        message="Daily usage loaded.",
        trace_id=getattr(request.state, "trace_id", None),
        data=DailyUsagePayload(
            usage=DailyUsageResponse.from_usage(usage, usage_date),
        ),
    )
