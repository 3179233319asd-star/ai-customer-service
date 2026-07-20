from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument


class KnowledgeChunkResponse(BaseModel):
    """Public chunk metadata returned after document ingestion."""

    uuid: str
    chunk_index: int
    content: str
    content_hash: str
    token_count: int
    page_number: int | None
    section_title: str | None
    vector_collection: str
    vector_id: str
    created_at: datetime

    @classmethod
    def from_chunk(cls, chunk: KnowledgeChunk) -> "KnowledgeChunkResponse":
        """Build a public chunk response from an ORM chunk."""

        return cls(
            uuid=chunk.uuid,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            content_hash=chunk.content_hash,
            token_count=chunk.token_count,
            page_number=chunk.page_number,
            section_title=chunk.section_title,
            vector_collection=chunk.vector_collection,
            vector_id=chunk.vector_id,
            created_at=chunk.created_at,
        )


class KnowledgeDocumentResponse(BaseModel):
    """Public knowledge document summary."""

    uuid: str
    original_filename: str
    stored_filename: str
    file_type: str
    mime_type: str
    storage_path: str
    file_size_bytes: int
    content_hash: str
    status: str
    chunk_count: int
    parser_version: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None
    chunks: list[KnowledgeChunkResponse]

    @classmethod
    def from_document(
        cls,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk] | None = None,
    ) -> "KnowledgeDocumentResponse":
        """Build a public document response from ORM models."""

        return cls(
            uuid=document.uuid,
            original_filename=document.original_filename,
            stored_filename=document.stored_filename,
            file_type=document.file_type,
            mime_type=document.mime_type,
            storage_path=document.storage_path,
            file_size_bytes=document.file_size_bytes,
            content_hash=document.content_hash,
            status=document.status,
            chunk_count=document.chunk_count,
            parser_version=document.parser_version,
            error_message=document.error_message,
            created_at=document.created_at,
            updated_at=document.updated_at,
            processed_at=document.processed_at,
            chunks=[
                KnowledgeChunkResponse.from_chunk(chunk)
                for chunk in chunks or []
            ],
        )


class KnowledgeDocumentPayload(BaseModel):
    """Wrapper payload for a single knowledge document."""

    document: KnowledgeDocumentResponse


class KnowledgeDocumentSummary(BaseModel):
    """Lightweight knowledge document summary for list views."""

    uuid: str
    original_filename: str
    file_type: str
    mime_type: str
    file_size_bytes: int
    status: str
    chunk_count: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None

    @classmethod
    def from_document(cls, document: KnowledgeDocument) -> "KnowledgeDocumentSummary":
        """Build a summary from an ORM document."""

        return cls(
            uuid=document.uuid,
            original_filename=document.original_filename,
            file_type=document.file_type,
            mime_type=document.mime_type,
            file_size_bytes=document.file_size_bytes,
            status=document.status,
            chunk_count=document.chunk_count,
            error_message=document.error_message,
            created_at=document.created_at,
            updated_at=document.updated_at,
            processed_at=document.processed_at,
        )


class KnowledgeDocumentListPayload(BaseModel):
    """Paginated knowledge document list response."""

    documents: list[KnowledgeDocumentSummary]
    total: int
    limit: int
    offset: int


class KnowledgeDocumentStatusResponse(BaseModel):
    """Lightweight document status for polling."""

    uuid: str
    status: str
    chunk_count: int
    error_message: str | None
    created_at: datetime
    processed_at: datetime | None
