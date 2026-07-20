from __future__ import annotations

from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.response import ApiResponse


class AppException(Exception):
    """Base class for predictable application errors."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Any | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class AuthenticationRequired(AppException):
    """Raised when a protected route has no valid authentication token."""

    def __init__(self, message: str = "Authentication is required.") -> None:
        super().__init__(
            code="AUTHENTICATION_REQUIRED",
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class PermissionDenied(AppException):
    """Raised when an authenticated principal lacks permission."""

    def __init__(self, message: str = "Permission denied.") -> None:
        super().__init__(
            code="PERMISSION_DENIED",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
        )


class UserAlreadyExists(AppException):
    """Raised when registering an email that already belongs to a user."""

    def __init__(self, message: str = "A user with this email already exists.") -> None:
        super().__init__(
            code="USER_ALREADY_EXISTS",
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )


class InvalidCredentials(AppException):
    """Raised when login credentials are invalid."""

    def __init__(self, message: str = "Invalid email or password.") -> None:
        super().__init__(
            code="INVALID_CREDENTIALS",
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class UserNotActive(AppException):
    """Raised when a locked, disabled, deleted, or missing user authenticates."""

    def __init__(self, message: str = "User account is not active.") -> None:
        super().__init__(
            code="USER_NOT_ACTIVE",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
        )


class SessionNotFound(AppException):
    """Raised when a conversation session is missing or not owned by the user."""

    def __init__(self, message: str = "Session was not found.") -> None:
        super().__init__(
            code="SESSION_NOT_FOUND",
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class DailyLimitExceeded(AppException):
    """Raised when a user has exhausted the daily chat quota."""

    def __init__(self, message: str = "Daily question limit exceeded.") -> None:
        super().__init__(
            code="DAILY_LIMIT_EXCEEDED",
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class MessageNotFound(AppException):
    """Raised when a message is missing or not owned by the user."""

    def __init__(self, message: str = "Message was not found.") -> None:
        super().__init__(
            code="MESSAGE_NOT_FOUND",
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class FeedbackAlreadyExists(AppException):
    """Raised when duplicate feedback is submitted."""

    def __init__(self, message: str = "Feedback already exists.") -> None:
        super().__init__(
            code="FEEDBACK_ALREADY_EXISTS",
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )


class FeedbackCitationNotFound(AppException):
    """Raised when feedback references a citation absent from the message."""

    def __init__(self, message: str = "Citation was not found on the message.") -> None:
        super().__init__(
            code="FEEDBACK_CITATION_NOT_FOUND",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class KnowledgeFileRequired(AppException):
    """Raised when an upload has no usable filename or content."""

    def __init__(self, message: str = "A knowledge file is required.") -> None:
        super().__init__(
            code="KNOWLEDGE_FILE_REQUIRED",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class KnowledgeFileTypeNotAllowed(AppException):
    """Raised when a knowledge upload uses an unsupported file type."""

    def __init__(self, message: str = "Knowledge file type is not allowed.") -> None:
        super().__init__(
            code="KNOWLEDGE_FILE_TYPE_NOT_ALLOWED",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class KnowledgeFileTooLarge(AppException):
    """Raised when a knowledge upload exceeds the configured size limit."""

    def __init__(self, message: str = "Knowledge file is too large.") -> None:
        super().__init__(
            code="KNOWLEDGE_FILE_TOO_LARGE",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class KnowledgeDocumentDuplicate(AppException):
    """Raised when the user uploads content that already exists."""

    def __init__(
        self,
        message: str = "Knowledge document content already exists.",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            code="KNOWLEDGE_DOCUMENT_DUPLICATE",
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class KnowledgeDocumentNotFound(AppException):
    """Raised when a knowledge document is missing or not owned by the user."""

    def __init__(self, message: str = "Knowledge document was not found.") -> None:
        super().__init__(
            code="KNOWLEDGE_DOCUMENT_NOT_FOUND",
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class KnowledgeBaseNotFound(AppException):
    """Raised when a knowledge base is missing or not owned by the user."""

    def __init__(self, message: str = "Knowledge base was not found.") -> None:
        super().__init__(
            code="KNOWLEDGE_BASE_NOT_FOUND",
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class KnowledgeParseFailed(AppException):
    """Raised when a knowledge document cannot be parsed into text."""

    def __init__(
        self,
        message: str = "Knowledge document parsing failed.",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            code="KNOWLEDGE_PARSE_FAILED",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class ServiceUnavailable(AppException):
    """Raised when a required infrastructure dependency is unavailable."""

    def __init__(
        self,
        message: str = "Service is unavailable.",
        details: Any | None = None,
    ) -> None:
        super().__init__(
            code="SERVICE_UNAVAILABLE",
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


def get_trace_id(request: Request) -> str | None:
    """Return the request trace id if middleware has assigned one."""

    return getattr(request.state, "trace_id", None)


def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """Map application exceptions to the standard response envelope."""

    response = ApiResponse.error_response(
        code=exc.code,
        message=exc.message,
        trace_id=get_trace_id(request),
        data=exc.details,
    )
    return JSONResponse(status_code=exc.status_code, content=response.model_dump())


def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Map framework HTTP exceptions to the standard response envelope."""

    response = ApiResponse.error_response(
        code=f"HTTP_{exc.status_code}",
        message=str(exc.detail),
        trace_id=get_trace_id(request),
    )
    return JSONResponse(status_code=exc.status_code, content=response.model_dump())


def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Map validation failures to the standard response envelope."""

    response = ApiResponse.error_response(
        code="VALIDATION_ERROR",
        message="Request validation failed.",
        trace_id=get_trace_id(request),
        data={"errors": jsonable_encoder(exc.errors())},
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=response.model_dump(),
    )


def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return a safe response for unexpected exceptions."""

    response = ApiResponse.error_response(
        code="INTERNAL_SERVER_ERROR",
        message="Internal server error.",
        trace_id=get_trace_id(request),
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response.model_dump(),
    )
