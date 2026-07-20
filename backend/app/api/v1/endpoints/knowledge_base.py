from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import get_current_user, get_knowledge_base_service
from app.models.user import User
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseListPayload,
    KnowledgeBasePayload,
    KnowledgeBaseUpdate,
)
from app.schemas.response import ApiResponse
from app.services.knowledge_base_service import KnowledgeBaseService

router = APIRouter(prefix="/knowledge-bases", tags=["knowledge-bases"])


@router.post(
    "",
    response_model=ApiResponse[KnowledgeBasePayload],
    status_code=status.HTTP_201_CREATED,
)
async def create_knowledge_base(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[KnowledgeBaseService, Depends(get_knowledge_base_service)],
    body: KnowledgeBaseCreate,
) -> ApiResponse[KnowledgeBasePayload]:
    """Create a new knowledge base."""

    result = await service.create(user=current_user, data=body)
    return ApiResponse.success_response(
        message="Knowledge base created.",
        trace_id=getattr(request.state, "trace_id", None),
        data=result,
    )


@router.get(
    "",
    response_model=ApiResponse[KnowledgeBaseListPayload],
)
async def list_knowledge_bases(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[KnowledgeBaseService, Depends(get_knowledge_base_service)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[KnowledgeBaseListPayload]:
    """List knowledge bases owned by the current user."""

    result = await service.list(user=current_user, offset=offset, limit=limit)
    return ApiResponse.success_response(
        message="Knowledge bases retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=result,
    )


@router.get(
    "/{kb_uuid}",
    response_model=ApiResponse[KnowledgeBasePayload],
)
async def get_knowledge_base(
    kb_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[KnowledgeBaseService, Depends(get_knowledge_base_service)],
) -> ApiResponse[KnowledgeBasePayload]:
    """Retrieve a single knowledge base owned by the current user."""

    result = await service.get(user=current_user, kb_uuid=kb_uuid)
    return ApiResponse.success_response(
        message="Knowledge base retrieved.",
        trace_id=getattr(request.state, "trace_id", None),
        data=result,
    )


@router.put(
    "/{kb_uuid}",
    response_model=ApiResponse[KnowledgeBasePayload],
)
async def update_knowledge_base(
    kb_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[KnowledgeBaseService, Depends(get_knowledge_base_service)],
    body: KnowledgeBaseUpdate,
) -> ApiResponse[KnowledgeBasePayload]:
    """Update a knowledge base's name or description."""

    result = await service.update(user=current_user, kb_uuid=kb_uuid, data=body)
    return ApiResponse.success_response(
        message="Knowledge base updated.",
        trace_id=getattr(request.state, "trace_id", None),
        data=result,
    )


@router.delete(
    "/{kb_uuid}",
    response_model=ApiResponse[KnowledgeBasePayload],
)
async def delete_knowledge_base(
    kb_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[KnowledgeBaseService, Depends(get_knowledge_base_service)],
) -> ApiResponse[KnowledgeBasePayload]:
    """Delete a knowledge base (cannot delete the default)."""

    result = await service.delete(user=current_user, kb_uuid=kb_uuid)
    return ApiResponse.success_response(
        message="Knowledge base deleted.",
        trace_id=getattr(request.state, "trace_id", None),
        data=result,
    )


@router.post(
    "/repair-counts",
    response_model=ApiResponse[KnowledgeBaseListPayload],
)
async def repair_knowledge_base_counts(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[KnowledgeBaseService, Depends(get_knowledge_base_service)],
) -> ApiResponse[KnowledgeBaseListPayload]:
    """Repair document counts for all knowledge bases owned by the current user."""

    result = await service.repair_counts(user=current_user)
    return ApiResponse.success_response(
        message="Knowledge base counts repaired.",
        trace_id=getattr(request.state, "trace_id", None),
        data=result,
    )
