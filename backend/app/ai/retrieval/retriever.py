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
    """Retrieve owned ready knowledge chunks for a user question.

    Supports multi-knowledge-base routing: queries each of the user's
    knowledge-base collections with a lightweight route query, picks the
    best-scoring collection, then retrieves full top-k chunks from it.
    Falls back to global retrieval when routing confidence is low."""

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
        self.session = session

    async def retrieve(
        self,
        *,
        user: User,
        question: str,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
    ) -> RetrievalResult:
        """Embed the question, route to best KB, and return owned ready chunks."""

        normalized_question = question.strip()
        effective_top_k = top_k or self.settings.rag_top_k
        effective_threshold = (
            self.settings.rag_similarity_threshold
            if similarity_threshold is None
            else similarity_threshold
        )

        query_embedding = await self._embed_query(normalized_question)
        kb_collections = await self._get_user_kb_collections(user)

        if len(kb_collections) <= 1:
            # Single collection or none — use the existing collection directly
            collection_name = (
                kb_collections[0]
                if kb_collections
                else self.settings.chroma_collection_name
            )
            candidates = await self._query_vectors_in_collection(
                query_embedding=query_embedding,
                top_k=max(effective_top_k * 5, effective_top_k),
                collection_name=collection_name,
            )
            items, snapshot = await self._build_result(
                candidates=candidates,
                normalized_question=normalized_question,
                effective_top_k=effective_top_k,
                effective_threshold=effective_threshold,
                user=user,
                collection_name=collection_name,
            )
            return RetrievalResult(items=items, snapshot=snapshot)

        # Multi-KB routing
        route_top_k = self.settings.rag_route_top_k
        route_threshold = self.settings.rag_route_threshold

        best_collection = None
        best_route_score = -1.0
        all_route_candidates: list[VectorSearchHit] = []

        for collection_name in kb_collections:
            route_hits = await self._query_vectors_in_collection(
                query_embedding=query_embedding,
                top_k=route_top_k,
                collection_name=collection_name,
            )
            all_route_candidates.extend(route_hits)
            if route_hits and route_hits[0].score > best_route_score:
                best_route_score = route_hits[0].score
                best_collection = collection_name

        if best_collection is not None and best_route_score >= route_threshold:
            # Route to the best collection with full top_k
            candidates = await self._query_vectors_in_collection(
                query_embedding=query_embedding,
                top_k=max(effective_top_k * 5, effective_top_k),
                collection_name=best_collection,
            )
            selected_collection = best_collection
        else:
            # Low routing confidence — use all candidates from all collections
            candidates = all_route_candidates
            candidates.sort(key=lambda h: h.score, reverse=True)
            selected_collection = "multi"

        items, snapshot = await self._build_result(
            candidates=candidates,
            normalized_question=normalized_question,
            effective_top_k=effective_top_k,
            effective_threshold=effective_threshold,
            user=user,
            collection_name=selected_collection,
        )
        return RetrievalResult(items=items, snapshot=snapshot)

    async def _get_user_kb_collections(self, user: User) -> list[str]:
        """Get all non-deleted collection names for the user."""

        from app.repositories.knowledge_base_repository import KnowledgeBaseRepository

        kb_repo = KnowledgeBaseRepository(self.session)
        kbs = await kb_repo.list_by_user(user_id=user.id, offset=0, limit=100)
        collections = [kb.collection_name for kb in kbs if kb.collection_name]
        if not collections:
            collections.append(self.settings.chroma_collection_name)
        return collections

    async def _build_result(
        self,
        *,
        candidates: list[VectorSearchHit],
        normalized_question: str,
        effective_top_k: int,
        effective_threshold: float,
        user: User,
        collection_name: str,
    ) -> tuple[list[RetrievalItem], RetrievalSnapshot]:
        """Build retrieval items and snapshot from candidates."""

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
        snapshot = RetrievalSnapshot(
            query=normalized_question,
            top_k=effective_top_k,
            similarity_threshold=effective_threshold,
            candidates_considered=len(candidates),
            returned_count=len(items),
            embedding_model=self.settings.embedding_model,
            vector_collection=collection_name,
        )
        return items, snapshot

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

    async def _query_vectors_in_collection(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
        collection_name: str,
    ) -> list[VectorSearchHit]:
        """Query vector candidates in a specific collection."""

        from app.ai.vector_store.chroma import ChromaVectorStore
        from app.ai.vector_store.memory import InMemoryVectorStore

        if isinstance(self.vector_store, InMemoryVectorStore):
            store = InMemoryVectorStore(collection_name=collection_name)
        elif isinstance(self.vector_store, ChromaVectorStore) and getattr(
            self.vector_store, "collection_name", None
        ) == collection_name:
            store = self.vector_store
        else:
            store = ChromaVectorStore(
                host=self.settings.chroma_host,
                port=self.settings.chroma_port,
                collection_name=collection_name,
            )
        try:
            return await store.query_chunks(
                query_embedding=query_embedding,
                top_k=top_k,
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
