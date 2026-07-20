from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationRequired, PermissionDenied
from app.db.session import get_db_session
from app.models.user import User
from app.services.chat_service import ChatService
from app.services.feedback_service import FeedbackService
from app.services.knowledge_base_service import KnowledgeBaseService
from app.services.knowledge_service import KnowledgeService
from app.services.admin_service import AdminService
from app.services.session_service import SessionService
from app.services.user_service import UserService

DbSession = Annotated[AsyncSession, Depends(get_db_session)]


def get_app_settings(request: Request) -> Settings:
    """Return settings attached to the current FastAPI application."""

    return getattr(request.app.state, "settings", get_settings())


AppSettings = Annotated[Settings, Depends(get_app_settings)]


def get_current_token_claims(request: Request) -> dict[str, Any]:
    """Return token claims attached by authentication middleware."""

    claims = getattr(request.state, "token_claims", None)
    if not claims:
        raise AuthenticationRequired()
    return claims


def get_user_service(
    session: DbSession,
    settings: AppSettings,
) -> UserService:
    """Return the request-scoped user service."""

    return UserService(session=session, settings=settings)


def get_session_service(session: DbSession) -> SessionService:
    """Return the request-scoped conversation session service."""

    return SessionService(session=session)


def get_chat_service(
    session: DbSession,
    settings: AppSettings,
) -> ChatService:
    """Return the request-scoped non-streaming chat service."""

    return ChatService(session=session, settings=settings)


def get_knowledge_service(
    session: DbSession,
    settings: AppSettings,
) -> KnowledgeService:
    """Return the request-scoped knowledge-base service."""

    return KnowledgeService(session=session, settings=settings)


def get_knowledge_base_service(
    session: DbSession,
    settings: AppSettings,
) -> KnowledgeBaseService:
    """Return the request-scoped knowledge-base management service."""

    return KnowledgeBaseService(session=session, settings=settings)


def get_feedback_service(session: DbSession) -> FeedbackService:
    """Return the request-scoped feedback service."""

    return FeedbackService(session=session)


def get_admin_service(
    session: DbSession,
    settings: AppSettings,
) -> AdminService:
    """Return the request-scoped admin analytics service."""

    return AdminService(session=session, settings=settings)


async def get_current_user(
    claims: Annotated[dict[str, Any], Depends(get_current_token_claims)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> User:
    """Resolve the current authenticated active user from JWT claims."""

    subject = claims.get("sub")
    if not subject:
        raise AuthenticationRequired("Authentication token subject is missing.")
    return await user_service.get_active_user_by_uuid(str(subject))


async def get_current_admin_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Resolve the current authenticated admin user."""

    if current_user.role != "admin":
        raise PermissionDenied("Administrator role is required.")
    return current_user
