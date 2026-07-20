from __future__ import annotations

from datetime import datetime

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_document import KnowledgeDocument


class KnowledgeDocumentRepository:
    """Database access boundary for knowledge document metadata."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_uuid(self, document_uuid: str) -> KnowledgeDocument | None:
        """Return a non-deleted knowledge document by public UUID."""

        result = await self.session.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.uuid == document_uuid,
                KnowledgeDocument.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_active_duplicate_for_user(
        self,
        *,
        user_id: int,
        content_hash: str,
    ) -> KnowledgeDocument | None:
        """Return an existing usable document with the same content hash."""

        result = await self.session.execute(
            select(KnowledgeDocument)
            .where(
                KnowledgeDocument.uploaded_by == user_id,
                KnowledgeDocument.content_hash == content_hash,
                KnowledgeDocument.deleted_at.is_(None),
                KnowledgeDocument.status.in_(
                    ("uploaded", "parsing", "parsed", "embedding", "ready"),
                ),
            )
            .order_by(desc(KnowledgeDocument.created_at), desc(KnowledgeDocument.id))
        )
        return result.scalars().first()

    async def get_owned_active_by_uuid(
        self,
        *,
        user_id: int,
        document_uuid: str,
    ) -> KnowledgeDocument | None:
        """Return one non-deleted document owned by a user."""

        result = await self.session.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.uuid == document_uuid,
                KnowledgeDocument.uploaded_by == user_id,
                KnowledgeDocument.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        knowledge_base_id: int,
        uploaded_by: int,
        original_filename: str,
        stored_filename: str,
        file_type: str,
        mime_type: str,
        storage_path: str,
        file_size_bytes: int,
        content_hash: str,
        status: str = "uploaded",
    ) -> KnowledgeDocument:
        """Create and persist knowledge document metadata."""

        document = KnowledgeDocument(
            knowledge_base_id=knowledge_base_id,
            uploaded_by=uploaded_by,
            original_filename=original_filename,
            stored_filename=stored_filename,
            file_type=file_type,
            mime_type=mime_type,
            storage_path=storage_path,
            file_size_bytes=file_size_bytes,
            content_hash=content_hash,
            status=status,
        )
        self.session.add(document)
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def mark_parsing(self, document: KnowledgeDocument) -> KnowledgeDocument:
        """Move a document into parsing status."""

        document.status = "parsing"
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def mark_parsed(
        self,
        document: KnowledgeDocument,
        *,
        chunk_count: int,
        parser_version: str,
        processed_at: datetime,
        metadata_json: dict[str, object] | None = None,
    ) -> KnowledgeDocument:
        """Move a document into parsed status after chunks are stored."""

        document.status = "parsed"
        document.chunk_count = chunk_count
        document.parser_version = parser_version
        document.error_message = None
        document.metadata_json = metadata_json
        document.processed_at = processed_at
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def mark_embedding(self, document: KnowledgeDocument) -> KnowledgeDocument:
        """Move a parsed document into embedding/indexing status."""

        document.status = "embedding"
        document.error_message = None
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def mark_ready(
        self,
        document: KnowledgeDocument,
        *,
        processed_at: datetime,
    ) -> KnowledgeDocument:
        """Move a fully indexed document into ready status."""

        document.status = "ready"
        document.error_message = None
        document.processed_at = processed_at
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def mark_failed(
        self,
        document: KnowledgeDocument,
        *,
        parser_version: str,
        error_message: str,
        processed_at: datetime,
        chunk_count: int = 0,
    ) -> KnowledgeDocument:
        """Move a document into failed status while retaining audit metadata."""

        document.status = "failed"
        document.chunk_count = chunk_count
        document.parser_version = parser_version
        document.error_message = error_message[:1024]
        document.processed_at = processed_at
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def soft_delete(
        self,
        document: KnowledgeDocument,
        *,
        deleted_at: datetime,
    ) -> KnowledgeDocument:
        """Mark a document deleted without removing audit metadata."""

        document.deleted_at = deleted_at
        await self.session.flush()
        await self.session.refresh(document)
        return document

    async def list_by_user(
        self,
        *,
        user_id: int,
        offset: int = 0,
        limit: int = 20,
    ) -> list[KnowledgeDocument]:
        """Return non-deleted documents owned by a user, newest first."""

        result = await self.session.execute(
            select(KnowledgeDocument)
            .where(
                KnowledgeDocument.uploaded_by == user_id,
                KnowledgeDocument.deleted_at.is_(None),
            )
            .order_by(desc(KnowledgeDocument.created_at))
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_user(self, *, user_id: int) -> int:
        """Return the total number of non-deleted documents for a user."""

        from sqlalchemy import func

        result = await self.session.execute(
            select(func.count())
            .select_from(KnowledgeDocument)
            .where(
                KnowledgeDocument.uploaded_by == user_id,
                KnowledgeDocument.deleted_at.is_(None),
            )
        )
        return result.scalar_one()

    async def count_active_by_kb(self, *, kb_id: int) -> int:
        """Return the number of non-deleted documents in a knowledge base."""

        from sqlalchemy import func

        result = await self.session.execute(
            select(func.count())
            .select_from(KnowledgeDocument)
            .where(
                KnowledgeDocument.knowledge_base_id == kb_id,
                KnowledgeDocument.deleted_at.is_(None),
            )
        )
        return result.scalar_one()
