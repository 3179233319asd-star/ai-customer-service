from __future__ import annotations

from app.ai.vector_store.base import VectorSearchHit, VectorStore
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument


class InMemoryVectorStore(VectorStore):
    """Process-local vector store for tests and offline development."""

    _collections: dict[str, dict[str, dict[str, object]]] = {}

    def __init__(self, *, collection_name: str) -> None:
        self.collection_name = collection_name

    async def upsert_chunks(
        self,
        *,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk],
        embeddings: list[list[float]],
    ) -> list[str]:
        """Store vectors in memory and return stable vector ids."""

        collection = self._collections.setdefault(self.collection_name, {})
        vector_ids: list[str] = []
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            vector_id = f"knowledge:{document.uuid}:{chunk.uuid}"
            collection[vector_id] = {
                "document_uuid": document.uuid,
                "chunk_uuid": chunk.uuid,
                "uploaded_by": document.uploaded_by,
                "content": chunk.content,
                "embedding": embedding,
            }
            vector_ids.append(vector_id)
        return vector_ids

    async def query_chunks(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
        user_id: int | None = None,
    ) -> list[VectorSearchHit]:
        """Return in-memory candidates ordered by cosine similarity."""

        collection = self._collections.get(self.collection_name, {})
        hits: list[VectorSearchHit] = []
        for vector_id, payload in collection.items():
            if user_id is not None and payload.get("uploaded_by") != user_id:
                continue
            embedding = payload.get("embedding")
            if not isinstance(embedding, list):
                continue
            hits.append(
                VectorSearchHit(
                    vector_id=vector_id,
                    score=self._cosine_similarity(query_embedding, embedding),
                )
        )
        return sorted(hits, key=lambda hit: hit.score, reverse=True)[:top_k]

    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        """Delete vector ids from the in-memory collection."""

        if not vector_ids:
            return
        collection = self._collections.get(self.collection_name)
        if collection is None:
            return
        for vector_id in vector_ids:
            collection.pop(vector_id, None)

    def _cosine_similarity(
        self,
        left: list[float],
        right: list[float],
    ) -> float:
        """Return cosine similarity for two numeric vectors."""

        if not left or not right or len(left) != len(right):
            return 0.0
        dot = sum(a * b for a, b in zip(left, right, strict=True))
        left_norm = sum(value * value for value in left) ** 0.5
        right_norm = sum(value * value for value in right) ** 0.5
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return dot / (left_norm * right_norm)
