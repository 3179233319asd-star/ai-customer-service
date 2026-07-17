from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import get_current_user, get_feedback_service
from app.models.user import User
from app.schemas.feedback import (
    CreateFeedbackRequest,
    FeedbackPayload,
    FeedbackResponse,
)
from app.schemas.response import ApiResponse
from app.services.feedback_service import FeedbackService

router = APIRouter(prefix="/messages", tags=["feedback"])


@router.post(
    "/{message_uuid}/feedback",
    response_model=ApiResponse[FeedbackPayload],
    status_code=status.HTTP_201_CREATED,
)
async def create_message_feedback(
    message_uuid: str,
    payload: CreateFeedbackRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    feedback_service: Annotated[FeedbackService, Depends(get_feedback_service)],
) -> ApiResponse[FeedbackPayload]:
    """Create feedback for an owned assistant message."""

    feedback, message = await feedback_service.create_feedback(
        user=current_user,
        message_uuid=message_uuid,
        rating=payload.rating,
        category=payload.category,
        comment=payload.comment,
        citation_id=payload.citation_id,
    )
    return ApiResponse.success_response(
        message="Feedback created.",
        trace_id=getattr(request.state, "trace_id", None),
        data=FeedbackPayload(
            feedback=FeedbackResponse.from_feedback(
                feedback=feedback,
                message=message,
            ),
        ),
    )
