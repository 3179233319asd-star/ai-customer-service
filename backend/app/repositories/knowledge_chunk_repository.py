from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chunking.text_chunker import TextChunk
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument


class KnowledgeChunkRepository:
    """Database access boundary for parsed knowledge chunks."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_many(
        self,
        *,
        document_id: int,
        chunks: list[TextChunk],
        embedding_model: str,
        vector_collection: str,
    ) -> list[KnowledgeChunk]:
        """Create chunks and stable future vector references."""

        records = [
            KnowledgeChunk(
                document_id=document_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                content_hash=chunk.content_hash,
                token_count=chunk.token_count,
                embedding_model=embedding_model,
                vector_collection=vector_collection,
                vector_id=f"pending:{document_id}:{chunk.chunk_index}:{chunk.content_hash[:12]}",
                page_number=chunk.page_number,
                section_title=chunk.section_title,
                metadata_json=chunk.metadata,
            )
            for chunk in chunks
        ]
        self.session.add_all(records)
        await self.session.flush()
        for record in records:
            await self.session.refresh(record)
        return records

    async def list_by_document(self, *, document_id: int) -> list[KnowledgeChunk]:
        """Return non-deleted chunks in source order."""

        result = await self.session.execute(
            select(KnowledgeChunk)
            .where(
                KnowledgeChunk.document_id == document_id,
                KnowledgeChunk.deleted_at.is_(None),
            )
            .order_by(KnowledgeChunk.chunk_index.asc())
        )
        return list(result.scalars().all())

    async def soft_delete_many(
        self,
        *,
        chunks: list[KnowledgeChunk],
        deleted_at: datetime,
    ) -> list[KnowledgeChunk]:
        """Mark chunks deleted without removing source text from audit storage."""

        for chunk in chunks:
            chunk.deleted_at = deleted_at
        await self.session.flush()
        for chunk in chunks:
            await self.session.refresh(chunk)
        return chunks

    async def update_vector_ids(
        self,
        *,
        chunks: list[KnowledgeChunk],
        vector_ids: list[str],
    ) -> list[KnowledgeChunk]:
        """Persist vector-store ids after a successful vector upsert."""

        if len(chunks) != len(vector_ids):
            raise ValueError("Chunk and vector id counts must match.")
        for chunk, vector_id in zip(chunks, vector_ids, strict=True):
            chunk.vector_id = vector_id
        await self.session.flush()
        for chunk in chunks:
            await self.session.refresh(chunk)
        return chunks

    async def list_ready_with_documents_by_vector_ids_for_user(
        self,
        *,
        vector_ids: list[str],
        user_id: int,
    ) -> list[tuple[KnowledgeChunk, KnowledgeDocument]]:
        """Return owned ready chunks and source documents matching vector ids."""

        if not vector_ids:
            return []
        result = await self.session.execute(
            select(KnowledgeChunk, KnowledgeDocument)
            .join(
                KnowledgeDocument,
                KnowledgeChunk.document_id == KnowledgeDocument.id,
            )
            .where(
                KnowledgeChunk.vector_id.in_(vector_ids),
                KnowledgeChunk.deleted_at.is_(None),
                KnowledgeDocument.uploaded_by == user_id,
                KnowledgeDocument.status == "ready",
                KnowledgeDocument.deleted_at.is_(None),
            )
        )
        rows_by_vector_id = {
            chunk.vector_id: (chunk, document)
            for chunk, document in result.all()
        }
        return [
            rows_by_vector_id[vector_id]
            for vector_id in vector_ids
            if vector_id in rows_by_vector_id
        ]
