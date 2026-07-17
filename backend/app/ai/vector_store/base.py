from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument


class VectorStoreError(Exception):
    """Raised when vector indexing fails."""


@dataclass(frozen=True)
class VectorSearchHit:
    """Candidate returned by vector similarity search."""

    vector_id: str
    score: float


class VectorStore(Protocol):
    """Boundary for indexing embedded knowledge chunks."""

    async def upsert_chunks(
        self,
        *,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk],
        embeddings: list[list[float]],
    ) -> list[str]:
        """Upsert chunks and return stored vector ids in chunk order."""

    async def query_chunks(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
        user_id: int | None = None,
    ) -> list[VectorSearchHit]:
        """Return vector candidates ordered by descending similarity."""

    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        """Delete vectors by id. Missing ids are treated as already deleted."""
