from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import get_current_user, get_user_service
from app.models.user import User
from app.schemas.response import ApiResponse
from app.schemas.user import (
    AuthTokenResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    UserProfile,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=ApiResponse[AuthTokenResponse],
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    request: Request,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> ApiResponse[AuthTokenResponse]:
    """Register a customer account and return a JWT access token."""

    auth_result = await user_service.register_user(
        email=str(payload.email),
        password=payload.password,
        full_name=payload.full_name,
    )
    return ApiResponse.success_response(
        message="User registered.",
        trace_id=getattr(request.state, "trace_id", None),
        data=AuthTokenResponse(
            access_token=auth_result.access_token,
            expires_in=auth_result.expires_in,
            user=UserProfile.from_user(auth_result.user),
        ),
    )


@router.post("/login", response_model=ApiResponse[AuthTokenResponse])
async def login(
    payload: LoginRequest,
    request: Request,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> ApiResponse[AuthTokenResponse]:
    """Authenticate with email and password and return a JWT access token."""

    auth_result = await user_service.authenticate_user(
        email=str(payload.email),
        password=payload.password,
    )
    return ApiResponse.success_response(
        message="User authenticated.",
        trace_id=getattr(request.state, "trace_id", None),
        data=AuthTokenResponse(
            access_token=auth_result.access_token,
            expires_in=auth_result.expires_in,
            user=UserProfile.from_user(auth_result.user),
        ),
    )


@router.post("/logout", response_model=ApiResponse[LogoutResponse])
async def logout(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[LogoutResponse]:
    """Acknowledge stateless JWT logout."""

    _ = current_user
    return ApiResponse.success_response(
        message="User logged out.",
        trace_id=getattr(request.state, "trace_id", None),
        data=LogoutResponse(
            revoked=False,
            message="Discard the access token on the client.",
        ),
    )
