from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from pydantic import BaseModel


class KnowledgeBaseCreate(BaseModel):
    """Request body for creating a knowledge base."""

    name: str
    description: str | None = None


class KnowledgeBaseUpdate(BaseModel):
    """Request body for updating a knowledge base."""

    name: str | None = None
    description: str | None = None


class KnowledgeBaseResponse(BaseModel):
    """Public knowledge base response."""

    uuid: str
    name: str
    description: str | None
    collection_name: str
    document_count: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_kb(cls, kb) -> "KnowledgeBaseResponse":
        from app.models.knowledge_base import KnowledgeBase

        return cls(
            uuid=kb.uuid,
            name=kb.name,
            description=kb.description,
            collection_name=kb.collection_name,
            document_count=kb.document_count,
            created_at=kb.created_at,
            updated_at=kb.updated_at,
        )


class KnowledgeBasePayload(BaseModel):
    """Wrapper payload for a single knowledge base."""

    knowledge_base: KnowledgeBaseResponse


class KnowledgeBaseListPayload(BaseModel):
    """Paginated knowledge base list response."""

    knowledge_bases: list[KnowledgeBaseResponse]
    total: int
    limit: int
    offset: int
