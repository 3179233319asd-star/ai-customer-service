from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.base import EmbeddingClient, EmbeddingError
from app.ai.embeddings.factory import build_embedding_client
from app.ai.chunking.text_chunker import TextChunker
from app.ai.parsers.document_parser import DocumentParseError, DocumentParser
from app.ai.vector_store.base import VectorStore, VectorStoreError
from app.ai.vector_store.chroma import ChromaVectorStore
from app.ai.vector_store.factory import build_vector_store
from app.ai.vector_store.memory import InMemoryVectorStore
from app.core.config import Settings
from app.core.exceptions import (
    KnowledgeBaseNotFound,
    KnowledgeDocumentDuplicate,
    KnowledgeDocumentNotFound,
    KnowledgeFileRequired,
    KnowledgeFileTooLarge,
    KnowledgeFileTypeNotAllowed,
    KnowledgeParseFailed,
    ServiceUnavailable,
)
from app.models.knowledge_base import KnowledgeBase
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.models.user import User
from app.repositories.daily_usage_repository import DailyUsageRepository
from app.repositories.knowledge_base_repository import KnowledgeBaseRepository
from app.repositories.knowledge_chunk_repository import KnowledgeChunkRepository
from app.repositories.knowledge_document_repository import KnowledgeDocumentRepository
from app.schemas.knowledge import (
    KnowledgeDocumentListPayload,
    KnowledgeDocumentPayload,
    KnowledgeDocumentResponse,
    KnowledgeDocumentStatusResponse,
    KnowledgeDocumentSummary,
)


@dataclass(frozen=True)
class KnowledgeUploadResult:
    """Result of a successful knowledge document upload."""

    document: KnowledgeDocument
    chunks: list[KnowledgeChunk]


class KnowledgeService:
    """Application service for knowledge-base ingestion."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        embedding_client: EmbeddingClient | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.documents = KnowledgeDocumentRepository(session)
        self.chunks = KnowledgeChunkRepository(session)
        self.kb_repo = KnowledgeBaseRepository(session)
        self.parser = DocumentParser()
        self.chunker = TextChunker(
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        )
        self.embedding_client = embedding_client or build_embedding_client(settings)
        self.vector_store = vector_store or build_vector_store(settings)
        self.daily_usage = DailyUsageRepository(session)

    async def upload_document(
        self,
        *,
        user: User,
        upload_file: UploadFile,
        knowledge_base_uuid: str | None = None,
    ) -> KnowledgeUploadResult:
        """Validate, store, parse, chunk, and persist a knowledge document."""

        original_filename = self._normalize_filename(upload_file.filename)
        file_type = self._extract_file_type(original_filename)
        content = await self._read_upload(upload_file)
        self._validate_content_size(content)
        content_hash = sha256(content).hexdigest()

        kb = await self._resolve_kb(
            user=user,
            knowledge_base_uuid=knowledge_base_uuid,
        )
        kb_vector_store = self._build_kb_vector_store(kb)

        try:
            duplicate = await self.documents.get_active_duplicate_for_user(
                user_id=user.id,
                content_hash=content_hash,
            )
            if duplicate:
                duplicate_chunks = await self.chunks.list_by_document(
                    document_id=duplicate.id,
                )
                raise KnowledgeDocumentDuplicate(
                    details=self._details(duplicate, duplicate_chunks),
                )

            storage_path, stored_filename = self._store_file(content, file_type)
            document = await self.documents.create(
                knowledge_base_id=kb.id,
                uploaded_by=user.id,
                original_filename=original_filename,
                stored_filename=stored_filename,
                file_type=file_type,
                mime_type=upload_file.content_type or "application/octet-stream",
                storage_path=str(storage_path),
                file_size_bytes=len(content),
                content_hash=content_hash,
            )
            await self.documents.mark_parsing(document)

            try:
                parsed = self.parser.parse(path=storage_path, file_type=file_type)
                text_chunks = self.chunker.chunk(
                    text=parsed.text,
                    file_type=file_type,
                    source_metadata=parsed.metadata,
                )
                if not text_chunks:
                    raise DocumentParseError("Document did not produce any chunks.")
            except DocumentParseError as exc:
                failed_document = await self.documents.mark_failed(
                    document,
                    parser_version="manual-parser-v1",
                    error_message=str(exc),
                    processed_at=self._now(),
                )
                await self.session.commit()
                raise KnowledgeParseFailed(
                    message=str(exc),
                    details=self._details(failed_document, []),
                ) from exc

            chunk_records = await self.chunks.create_many(
                document_id=document.id,
                chunks=text_chunks,
                embedding_model=self.settings.embedding_model,
                vector_collection=kb.collection_name,
            )
            parsed_document = await self.documents.mark_parsed(
                document,
                chunk_count=len(chunk_records),
                parser_version=parsed.parser_version,
                processed_at=self._now(),
                metadata_json=parsed.metadata,
            )
            try:
                indexed_chunks = await self._embed_and_index(
                    document=parsed_document,
                    chunks=chunk_records,
                    vector_store=kb_vector_store,
                )
                ready_document = await self.documents.mark_ready(
                    parsed_document,
                    processed_at=self._now(),
                )
                await self.kb_repo.increment_document_count(kb)
                embedding_tokens = sum(c.token_count for c in indexed_chunks)
                await self.daily_usage.increment_upload(
                    user_id=user.id,
                    embedding_tokens=embedding_tokens,
                )
            except (EmbeddingError, VectorStoreError) as exc:
                failed_document = await self.documents.mark_failed(
                    parsed_document,
                    parser_version=parsed.parser_version,
                    error_message=str(exc),
                    processed_at=self._now(),
                    chunk_count=len(chunk_records),
                )
                await self.session.commit()
                raise ServiceUnavailable(
                    "Unable to index knowledge document.",
                    details=self._details(failed_document, chunk_records),
                ) from exc
            await self.session.commit()
            return KnowledgeUploadResult(
                document=ready_document,
                chunks=indexed_chunks,
            )
        except (KnowledgeDocumentDuplicate, KnowledgeParseFailed):
            raise
        except SQLAlchemyError as exc:
            await self.session.rollback()
            if "storage_path" in locals():
                self._delete_file(storage_path)
            raise ServiceUnavailable("Unable to persist knowledge document.") from exc
        except OSError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to store knowledge document.") from exc

    async def delete_document(
        self,
        *,
        document_uuid: str,
    ) -> KnowledgeUploadResult:
        """Soft-delete any non-deleted knowledge document, chunks, and vectors (admin)."""

        document = await self.documents.get_by_uuid(document_uuid)
        if document is None:
            raise KnowledgeDocumentNotFound()

        chunks = await self.chunks.list_by_document(document_id=document.id)
        vector_ids = [
            chunk.vector_id
            for chunk in chunks
            if chunk.vector_id and not chunk.vector_id.startswith("pending:")
        ]

        try:
            try:
                await self.vector_store.delete_vectors(vector_ids=vector_ids)
            except VectorStoreError:
                raise
            except Exception as exc:
                raise VectorStoreError("Vector store deletion failed.") from exc
            deleted_at = self._now()
            await self.chunks.soft_delete_many(chunks=chunks, deleted_at=deleted_at)
            deleted_document = await self.documents.soft_delete(
                document,
                deleted_at=deleted_at,
            )
            # Decrement the knowledge base document count
            kb = await self.kb_repo.get_by_id(kb_id=document.knowledge_base_id)
            if kb is not None:
                await self.kb_repo.decrement_document_count(kb)
            await self.session.commit()
            return KnowledgeUploadResult(document=deleted_document, chunks=chunks)
        except VectorStoreError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to delete knowledge vectors.") from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to delete knowledge document.") from exc

    async def list_documents(
        self,
        *,
        user: User,
        offset: int = 0,
        limit: int = 20,
    ) -> KnowledgeDocumentListPayload:
        """Return a paginated list of the user's knowledge documents."""

        documents = await self.documents.list_by_user(
            user_id=user.id,
            offset=offset,
            limit=limit,
        )
        total = await self.documents.count_by_user(user_id=user.id)
        return KnowledgeDocumentListPayload(
            documents=[
                KnowledgeDocumentSummary.from_document(doc) for doc in documents
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_document(
        self,
        *,
        user: User,
        document_uuid: str,
    ) -> KnowledgeDocumentPayload:
        """Return a single knowledge document with its chunks, owner-only."""

        document = await self.documents.get_owned_active_by_uuid(
            user_id=user.id,
            document_uuid=document_uuid,
        )
        if document is None:
            raise KnowledgeDocumentNotFound()

        chunks = await self.chunks.list_by_document(document_id=document.id)
        return KnowledgeDocumentPayload(
            document=KnowledgeDocumentResponse.from_document(document, chunks),
        )

    async def get_document_status(
        self,
        *,
        user: User,
        document_uuid: str,
    ) -> KnowledgeDocumentStatusResponse:
        """Return lightweight status for a single document, owner-only."""

        document = await self.documents.get_owned_active_by_uuid(
            user_id=user.id,
            document_uuid=document_uuid,
        )
        if document is None:
            raise KnowledgeDocumentNotFound()

        return KnowledgeDocumentStatusResponse(
            uuid=document.uuid,
            status=document.status,
            chunk_count=document.chunk_count,
            error_message=document.error_message,
            created_at=document.created_at,
            processed_at=document.processed_at,
        )

    def _normalize_filename(self, filename: str | None) -> str:
        """Return a safe original filename."""

        if not filename:
            raise KnowledgeFileRequired("Uploaded file must include a filename.")
        normalized = Path(filename).name.strip()
        if not normalized:
            raise KnowledgeFileRequired("Uploaded file must include a filename.")
        return normalized

    def _extract_file_type(self, filename: str) -> str:
        """Validate and return the configured file extension without a dot."""

        suffix = Path(filename).suffix.lower()
        allowed = {
            extension.strip().lower()
            for extension in self.settings.allowed_upload_extensions.split(",")
            if extension.strip()
        }
        if not suffix or suffix not in allowed:
            raise KnowledgeFileTypeNotAllowed(
                "Only txt, md, and pdf knowledge files are supported.",
            )
        return suffix.lstrip(".")

    async def _read_upload(self, upload_file: UploadFile) -> bytes:
        """Read uploaded file content and reject empty payloads."""

        content = await upload_file.read()
        if not content:
            raise KnowledgeFileRequired("Uploaded file content must not be empty.")
        return content

    def _validate_content_size(self, content: bytes) -> None:
        """Validate upload size against settings."""

        max_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise KnowledgeFileTooLarge(
                f"Uploaded file exceeds {self.settings.max_upload_size_mb} MB.",
            )

    def _store_file(self, content: bytes, file_type: str) -> tuple[Path, str]:
        """Store upload content under the configured upload directory."""

        upload_directory = Path(self.settings.upload_directory)
        upload_directory.mkdir(parents=True, exist_ok=True)
        stored_filename = f"{uuid4().hex}.{file_type}"
        storage_path = upload_directory / stored_filename
        storage_path.write_bytes(content)
        return storage_path, stored_filename

    def _delete_file(self, storage_path: Path) -> None:
        """Best-effort cleanup for files written before a failed transaction."""

        try:
            storage_path.unlink(missing_ok=True)
        except OSError:
            pass

    async def _embed_and_index(
        self,
        *,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk],
        vector_store: VectorStore,
    ) -> list[KnowledgeChunk]:
        """Generate embeddings, upsert vectors, and persist vector ids."""

        await self.documents.mark_embedding(document)
        embeddings = await self._embed_chunks(chunks)
        vector_ids = await self._upsert_vectors(
            document=document,
            chunks=chunks,
            embeddings=embeddings,
            vector_store=vector_store,
        )
        return await self.chunks.update_vector_ids(
            chunks=chunks,
            vector_ids=vector_ids,
        )

    async def _resolve_kb(
        self,
        *,
        user: User,
        knowledge_base_uuid: str | None,
    ) -> KnowledgeBase:
        """Resolve the target knowledge base, auto-creating a default if needed."""

        if knowledge_base_uuid:
            kb = await self.kb_repo.get_owned_by_uuid(
                user_id=user.id,
                kb_uuid=knowledge_base_uuid,
            )
            if kb is None:
                raise KnowledgeBaseNotFound()
            return kb

        # Use or create the default knowledge base
        from app.services.knowledge_base_service import KnowledgeBaseService

        kb_service = KnowledgeBaseService(
            session=self.session,
            settings=self.settings,
        )
        return await kb_service.ensure_default(user_id=user.id)

    def _build_kb_vector_store(self, kb: KnowledgeBase) -> VectorStore:
        """Build a vector store targeting a specific knowledge base collection."""

        if isinstance(self.vector_store, InMemoryVectorStore):
            return InMemoryVectorStore(collection_name=kb.collection_name)
        return ChromaVectorStore(
            host=self.settings.chroma_host,
            port=self.settings.chroma_port,
            collection_name=kb.collection_name,
            persist_directory=self.settings.chroma_persist_directory,
        )

    def _details(
        self,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk],
    ) -> dict[str, object]:
        """Return JSON-safe document details for business exceptions."""

        payload = KnowledgeDocumentPayload(
            document=KnowledgeDocumentResponse.from_document(document, chunks),
        )
        return payload.model_dump(mode="json")

    def _now(self) -> datetime:
        """Return a timezone-naive UTC timestamp for existing models."""

        return datetime.now(tz=UTC).replace(tzinfo=None)

    async def _embed_chunks(self, chunks: list[KnowledgeChunk]) -> list[list[float]]:
        """Generate one embedding per chunk and validate the provider response."""

        try:
            embeddings = await self.embedding_client.embed_texts(
                [chunk.content for chunk in chunks],
            )
        except EmbeddingError:
            raise
        except Exception as exc:
            raise EmbeddingError("Embedding generation failed.") from exc
        if len(embeddings) != len(chunks):
            raise EmbeddingError("Embedding provider returned the wrong vector count.")
        return embeddings

    async def _upsert_vectors(
        self,
        *,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk],
        embeddings: list[list[float]],
        vector_store: VectorStore,
    ) -> list[str]:
        """Write embeddings to the configured vector store."""

        try:
            vector_ids = await vector_store.upsert_chunks(
                document=document,
                chunks=chunks,
                embeddings=embeddings,
            )
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError("Vector store indexing failed.") from exc
        if len(vector_ids) != len(chunks):
            raise VectorStoreError("Vector store returned the wrong id count.")
        return vector_ids
