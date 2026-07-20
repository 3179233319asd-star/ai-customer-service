from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse

from app.api.deps import (
    AppSettings,
    get_chat_service,
    get_current_user,
    get_session_service,
)
from app.core.exceptions import AppException
from app.models.user import User
from app.schemas.response import ApiResponse
from app.schemas.session import (
    AppendMessageRequest,
    ChatRequest,
    ChatTurnPayload,
    ChatTurnResponse,
    CreateSessionRequest,
    MessagePayload,
    MessageResponse,
    SessionDetailPayload,
    SessionListPayload,
    SessionPayload,
    SessionSummary,
)
from app.services.chat_service import ChatService
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["sessions"])


def validate_chat_question_length(content: str, max_question_length: int) -> None:
    """Reject chat questions that exceed the configured product limit."""

    if len(content) <= max_question_length:
        return
    raise AppException(
        code="VALIDATION_ERROR",
        message="Request validation failed.",
        status_code=422,
        details={
            "errors": [
                {
                    "type": "string_too_long",
                    "loc": ["body", "content"],
                    "msg": (
                        "Chat content must be at most "
                        f"{max_question_length} characters."
                    ),
                    "input_length": len(content),
                    "ctx": {"max_length": max_question_length},
                }
            ]
        },
    )


def encode_sse_event(event: str, data: dict[str, object]) -> str:
    """Encode one Server-Sent Events message."""

    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}\n\n"
    )


@router.post(
    "",
    response_model=ApiResponse[SessionPayload],
    status_code=status.HTTP_201_CREATED,
)
async def create_session(
    payload: CreateSessionRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
) -> ApiResponse[SessionPayload]:
    """Create a conversation session for the current user."""

    conversation = await session_service.create_session(
        user=current_user,
        title=payload.title,
        channel=payload.channel,
    )
    return ApiResponse.success_response(
        message="Session created.",
        trace_id=getattr(request.state, "trace_id", None),
        data=SessionPayload(
            session=SessionSummary.from_session(
                conversation=conversation,
                message_count=0,
            ),
        ),
    )


@router.get("", response_model=ApiResponse[SessionListPayload])
async def list_sessions(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[SessionListPayload]:
    """Return current user's conversation sessions."""

    result = await session_service.list_sessions(
        user=current_user,
        limit=limit,
        offset=offset,
    )
    return ApiResponse.success_response(
        message="Sessions loaded.",
        trace_id=getattr(request.state, "trace_id", None),
        data=SessionListPayload(
            sessions=[
                SessionSummary.from_session(
                    conversation=conversation,
                    message_count=result.message_counts.get(conversation.id, 0),
                )
                for conversation in result.sessions
            ],
            total=result.total,
            limit=limit,
            offset=offset,
        ),
    )


@router.get("/{session_uuid}", response_model=ApiResponse[SessionDetailPayload])
async def get_session_detail(
    session_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
) -> ApiResponse[SessionDetailPayload]:
    """Return one owned conversation session and its messages."""

    result = await session_service.get_session_detail(
        user=current_user,
        session_uuid=session_uuid,
    )
    return ApiResponse.success_response(
        message="Session loaded.",
        trace_id=getattr(request.state, "trace_id", None),
        data=SessionDetailPayload(
            session=SessionSummary.from_session(
                conversation=result.session,
                message_count=result.message_count,
            ),
            messages=[
                MessageResponse.from_message(
                    message=message,
                    user_uuid=current_user.uuid if message.user_id == current_user.id else None,
                )
                for message in result.messages
            ],
        ),
    )


@router.post(
    "/{session_uuid}/messages",
    response_model=ApiResponse[MessagePayload],
    status_code=status.HTTP_201_CREATED,
)
async def append_message(
    session_uuid: str,
    payload: AppendMessageRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
) -> ApiResponse[MessagePayload]:
    """Append a user-authored message to an owned conversation session."""

    message = await session_service.append_user_message(
        user=current_user,
        session_uuid=session_uuid,
        content=payload.content,
    )
    return ApiResponse.success_response(
        message="Message appended.",
        trace_id=getattr(request.state, "trace_id", None),
        data=MessagePayload(
            message=MessageResponse.from_message(
                message=message,
                user_uuid=current_user.uuid,
            ),
        ),
    )


@router.post(
    "/{session_uuid}/chat/stream",
    status_code=status.HTTP_200_OK,
)
async def stream_chat_turn(
    session_uuid: str,
    payload: ChatRequest,
    request: Request,
    settings: AppSettings,
    current_user: Annotated[User, Depends(get_current_user)],
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
) -> StreamingResponse:
    """Create one streaming RAG chat turn in an owned session."""

    validate_chat_question_length(
        content=payload.content,
        max_question_length=settings.max_question_length,
    )
    await chat_service.ensure_owned_session(
        user=current_user,
        session_uuid=session_uuid,
    )

    async def event_stream() -> AsyncIterator[str]:
        try:
            async for event in chat_service.stream_chat_turn(
                user=current_user,
                session_uuid=session_uuid,
                content=payload.content,
                is_disconnected=request.is_disconnected,
            ):
                yield encode_sse_event(event.event, event.data)
        except AppException as exc:
            yield encode_sse_event(
                "error",
                {
                    "code": exc.code,
                    "message": exc.message,
                },
            )
        except Exception as exc:
            yield encode_sse_event(
                "error",
                {
                    "code": exc.__class__.__name__,
                    "message": str(exc) or "Chat stream failed.",
                },
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/{session_uuid}/chat",
    response_model=ApiResponse[ChatTurnPayload],
    status_code=status.HTTP_201_CREATED,
)
async def create_chat_turn(
    session_uuid: str,
    payload: ChatRequest,
    request: Request,
    settings: AppSettings,
    current_user: Annotated[User, Depends(get_current_user)],
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
) -> ApiResponse[ChatTurnPayload]:
    """Create one non-streaming RAG chat turn in an owned session."""

    validate_chat_question_length(
        content=payload.content,
        max_question_length=settings.max_question_length,
    )
    result = await chat_service.create_chat_turn(
        user=current_user,
        session_uuid=session_uuid,
        content=payload.content,
    )
    return ApiResponse.success_response(
        message="Chat turn created.",
        trace_id=getattr(request.state, "trace_id", None),
        data=ChatTurnPayload(
            turn=ChatTurnResponse(
                user_message=MessageResponse.from_message(
                    message=result.user_message,
                    user_uuid=current_user.uuid,
                ),
                assistant_message=MessageResponse.from_message(
                    message=result.assistant_message,
                    user_uuid=None,
                ),
            ),
        ),
    )


@router.post(
    "/{session_uuid}/archive",
    response_model=ApiResponse[dict],
    status_code=status.HTTP_200_OK,
)
async def archive_session(
    session_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
) -> ApiResponse[dict]:
    """Soft-delete (archive) an owned conversation session."""

    await session_service.delete_session(
        user=current_user,
        session_uuid=session_uuid,
    )
    return ApiResponse.success_response(
        message="Session deleted.",
        trace_id=getattr(request.state, "trace_id", None),
    )


@router.put("/{session_uuid}", response_model=ApiResponse[SessionPayload])
async def update_session(
    session_uuid: str,
    payload: CreateSessionRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
) -> ApiResponse[SessionPayload]:
    """Update the title of an owned conversation session."""

    conversation = await session_service.update_title(
        user=current_user,
        session_uuid=session_uuid,
        title=payload.title or "",
    )
    return ApiResponse.success_response(
        message="Session updated.",
        trace_id=getattr(request.state, "trace_id", None),
        data=SessionPayload(
            session=SessionSummary.from_session(
                conversation=conversation,
                message_count=0,
            ),
        ),
    )
