from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.base import EmbeddingClient, EmbeddingError
from app.ai.embeddings.factory import build_embedding_client
from app.ai.vector_store.base import VectorSearchHit, VectorStore, VectorStoreError
from app.ai.vector_store.factory import build_vector_store
from app.core.config import Settings
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.models.user import User
from app.repositories.knowledge_chunk_repository import KnowledgeChunkRepository


@dataclass(frozen=True)
class RetrievalCitation:
    """Citation metadata for one retrieved knowledge chunk."""

    document_uuid: str
    chunk_uuid: str
    original_filename: str
    chunk_index: int
    vector_id: str
    page_number: int | None
    section_title: str | None


@dataclass(frozen=True)
class RetrievalItem:
    """Retrieved chunk plus ranking and citation data."""

    rank: int
    score: float
    content: str
    token_count: int
    citation: RetrievalCitation


@dataclass(frozen=True)
class RetrievalSnapshot:
    """Serializable retrieval diagnostics for future message persistence."""

    query: str
    top_k: int
    similarity_threshold: float
    candidates_considered: int
    returned_count: int
    embedding_model: str
    vector_collection: str


@dataclass(frozen=True)
class RetrievalResult:
    """Retriever output consumed by prompt building and citation rendering."""

    items: list[RetrievalItem]
    snapshot: RetrievalSnapshot


class KnowledgeRetriever:
    """Retrieve owned ready knowledge chunks for a user question."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        embedding_client: EmbeddingClient | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        self.settings = settings
        self.embedding_client = embedding_client or build_embedding_client(settings)
        self.vector_store = vector_store or build_vector_store(settings)
        self.chunks = KnowledgeChunkRepository(session)

    async def retrieve(
        self,
        *,
        user: User,
        question: str,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
    ) -> RetrievalResult:
        """Embed the question, search vectors, and return owned ready chunks."""

        normalized_question = question.strip()
        effective_top_k = top_k or self.settings.rag_top_k
        effective_threshold = (
            self.settings.rag_similarity_threshold
            if similarity_threshold is None
            else similarity_threshold
        )
        query_embedding = await self._embed_query(normalized_question)
        candidates = await self._query_vectors(
            query_embedding=query_embedding,
            top_k=max(effective_top_k * 5, effective_top_k),
            user_id=user.id,
        )
        thresholded_candidates = [
            candidate
            for candidate in candidates
            if candidate.score >= effective_threshold
        ]
        rows = await self.chunks.list_ready_with_documents_by_vector_ids_for_user(
            vector_ids=[candidate.vector_id for candidate in thresholded_candidates],
            user_id=user.id,
        )
        scores_by_vector_id = {
            candidate.vector_id: candidate.score
            for candidate in thresholded_candidates
        }
        items = self._build_items(
            rows=rows[:effective_top_k],
            scores_by_vector_id=scores_by_vector_id,
        )
        return RetrievalResult(
            items=items,
            snapshot=RetrievalSnapshot(
                query=normalized_question,
                top_k=effective_top_k,
                similarity_threshold=effective_threshold,
                candidates_considered=len(candidates),
                returned_count=len(items),
                embedding_model=self.settings.embedding_model,
                vector_collection=self.settings.chroma_collection_name,
            ),
        )

    async def _embed_query(self, query: str) -> list[float]:
        """Generate and validate the query embedding."""

        try:
            embeddings = await self.embedding_client.embed_texts([query])
        except EmbeddingError:
            raise
        except Exception as exc:
            raise EmbeddingError("Query embedding generation failed.") from exc
        if len(embeddings) != 1:
            raise EmbeddingError("Embedding provider returned the wrong query count.")
        return embeddings[0]

    async def _query_vectors(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
        user_id: int,
    ) -> list[VectorSearchHit]:
        """Query vector candidates through the configured vector store."""

        try:
            return await self.vector_store.query_chunks(
                query_embedding=query_embedding,
                top_k=top_k,
                user_id=user_id,
            )
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError("Vector retrieval failed.") from exc

    def _build_items(
        self,
        *,
        rows: list[tuple[KnowledgeChunk, KnowledgeDocument]],
        scores_by_vector_id: dict[str, float],
    ) -> list[RetrievalItem]:
        """Build ranked retrieval items from database rows."""

        items: list[RetrievalItem] = []
        for rank, (chunk, document) in enumerate(rows, start=1):
            items.append(
                RetrievalItem(
                    rank=rank,
                    score=scores_by_vector_id[chunk.vector_id],
                    content=chunk.content,
                    token_count=chunk.token_count,
                    citation=RetrievalCitation(
                        document_uuid=document.uuid,
                        chunk_uuid=chunk.uuid,
                        original_filename=document.original_filename,
                        chunk_index=chunk.chunk_index,
                        vector_id=chunk.vector_id,
                        page_number=chunk.page_number,
                        section_title=chunk.section_title,
                    ),
                )
            )
        return items
