from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, UploadFile, status

from app.api.deps import get_current_user, get_knowledge_service
from app.models.user import User
from app.schemas.knowledge import KnowledgeDocumentPayload, KnowledgeDocumentResponse
from app.schemas.response import ApiResponse
from app.services.knowledge_service import KnowledgeService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post(
    "/documents",
    response_model=ApiResponse[KnowledgeDocumentPayload],
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    file: UploadFile = File(...),
) -> ApiResponse[KnowledgeDocumentPayload]:
    """Upload, parse, and chunk a knowledge-base document."""

    result = await knowledge_service.upload_document(
        user=current_user,
        upload_file=file,
    )
    return ApiResponse.success_response(
        message="Knowledge document uploaded.",
        trace_id=getattr(request.state, "trace_id", None),
        data=KnowledgeDocumentPayload(
            document=KnowledgeDocumentResponse.from_document(
                result.document,
                result.chunks,
            ),
        ),
    )


@router.delete(
    "/documents/{document_uuid}",
    response_model=ApiResponse[KnowledgeDocumentPayload],
)
async def delete_document(
    document_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> ApiResponse[KnowledgeDocumentPayload]:
    """Delete an owned knowledge-base document and its vectors."""

    result = await knowledge_service.delete_document(
        user=current_user,
        document_uuid=document_uuid,
    )
    return ApiResponse.success_response(
        message="Knowledge document deleted.",
        trace_id=getattr(request.state, "trace_id", None),
        data=KnowledgeDocumentPayload(
            document=KnowledgeDocumentResponse.from_document(
                result.document,
                result.chunks,
            ),
        ),
    )
