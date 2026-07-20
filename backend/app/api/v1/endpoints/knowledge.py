from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status

from app.api.deps import get_current_admin_user, get_current_user, get_knowledge_service
from app.models.user import User
from app.schemas.knowledge import (
    KnowledgeDocumentListPayload,
    KnowledgeDocumentPayload,
    KnowledgeDocumentResponse,
    KnowledgeDocumentStatusResponse,
)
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
    knowledge_base_uuid: str | None = None,
) -> ApiResponse[KnowledgeDocumentPayload]:
    """Upload, parse, and chunk a knowledge-base document."""

    result = await knowledge_service.upload_document(
        user=current_user,
        upload_file=file,
        knowledge_base_uuid=knowledge_base_uuid,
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
    _admin: Annotated[User, Depends(get_current_admin_user)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> ApiResponse[KnowledgeDocumentPayload]:
    """Delete a knowledge-base document and its vectors (admin only)."""

    result = await knowledge_service.delete_document(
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


@router.get(
    "/documents",
    response_model=ApiResponse[KnowledgeDocumentListPayload],
)
async def list_documents(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[KnowledgeDocumentListPayload]:
    """List knowledge documents owned by the current user."""

    data = await knowledge_service.list_documents(
        user=current_user,
        offset=offset,
        limit=limit,
    )
    return ApiResponse.success_response(
        message="Knowledge documents retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )


@router.get(
    "/documents/{document_uuid}",
    response_model=ApiResponse[KnowledgeDocumentPayload],
)
async def get_document(
    document_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> ApiResponse[KnowledgeDocumentPayload]:
    """Retrieve a single knowledge document owned by the current user."""

    data = await knowledge_service.get_document(
        user=current_user,
        document_uuid=document_uuid,
    )
    return ApiResponse.success_response(
        message="Knowledge document retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )


@router.get(
    "/documents/{document_uuid}/status",
    response_model=ApiResponse[KnowledgeDocumentStatusResponse],
)
async def get_document_status(
    document_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> ApiResponse[KnowledgeDocumentStatusResponse]:
    """Retrieve lightweight processing status for an owned document."""

    data = await knowledge_service.get_document_status(
        user=current_user,
        document_uuid=document_uuid,
    )
    return ApiResponse.success_response(
        message="Knowledge document status retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=data,
    )
