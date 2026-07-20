from __future__ import annotations

import asyncio
import json

from app.ai.vector_store.base import VectorSearchHit, VectorStore, VectorStoreError
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument


class ChromaVectorStore(VectorStore):
    """Chroma-backed vector index for knowledge chunks.

    Uses PersistentClient (local file mode) by default — no separate
    Chroma server needed. Switch to HttpClient by setting CHROMA_HOST
    to a non-localhost address.
    """

    def __init__(
        self,
        *,
        host: str,
        port: int,
        collection_name: str,
        persist_directory: str,
    ) -> None:
        self.host = host
        self.port = port
        self.collection_name = collection_name
        self.persist_directory = persist_directory

    async def upsert_chunks(
        self,
        *,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk],
        embeddings: list[list[float]],
    ) -> list[str]:
        """Upsert embedded chunks into Chroma."""

        if len(chunks) != len(embeddings):
            raise VectorStoreError("Chunk and embedding counts do not match.")
        try:
            return await asyncio.to_thread(
                self._upsert_sync,
                document,
                chunks,
                embeddings,
            )
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError("Chroma vector upsert failed.") from exc

    async def query_chunks(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
        user_id: int | None = None,
    ) -> list[VectorSearchHit]:
        """Query Chroma for vector candidates."""

        try:
            return await asyncio.to_thread(
                self._query_sync,
                query_embedding,
                top_k,
                user_id,
            )
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError("Chroma vector query failed.") from exc

    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        """Delete vector ids from Chroma."""

        if not vector_ids:
            return
        try:
            await asyncio.to_thread(self._delete_sync, vector_ids)
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError("Chroma vector delete failed.") from exc

    def _upsert_sync(
        self,
        document: KnowledgeDocument,
        chunks: list[KnowledgeChunk],
        embeddings: list[list[float]],
    ) -> list[str]:
        """Run the blocking Chroma client call."""

        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError("chromadb package is not installed.") from exc

        client = self._get_client()
        collection = client.get_or_create_collection(name=self.collection_name)
        vector_ids = [f"knowledge:{document.uuid}:{chunk.uuid}" for chunk in chunks]
        collection.upsert(
            ids=vector_ids,
            embeddings=embeddings,
            documents=[chunk.content for chunk in chunks],
            metadatas=[self._metadata(document, chunk) for chunk in chunks],
        )
        return vector_ids

    def _query_sync(
        self,
        query_embedding: list[float],
        top_k: int,
        user_id: int | None,
    ) -> list[VectorSearchHit]:
        """Run the blocking Chroma query call."""

        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError("chromadb package is not installed.") from exc

        client = self._get_client()
        collection = client.get_or_create_collection(name=self.collection_name)
        query_kwargs: dict[str, object] = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
        }
        if user_id is not None:
            query_kwargs["where"] = {"uploaded_by": user_id}
        result = collection.query(**query_kwargs)
        ids = result.get("ids", [[]])[0]
        distances = result.get("distances", [[]])[0]
        return [
            VectorSearchHit(
                vector_id=str(vector_id),
                score=max(0.0, 1.0 - float(distance)),
            )
            for vector_id, distance in zip(ids, distances, strict=False)
        ]

    def _delete_sync(self, vector_ids: list[str]) -> None:
        """Run the blocking Chroma delete call."""

        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError("chromadb package is not installed.") from exc

        client = self._get_client()
        collection = client.get_or_create_collection(name=self.collection_name)
        collection.delete(ids=vector_ids)

    def _get_client(self):
        """Return a Chroma client — PersistentClient for local, HttpClient for remote."""
        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError("chromadb package is not installed.") from exc

        # Use PersistentClient (local file mode) when host is localhost
        if self.host in ("localhost", "127.0.0.1", "::1"):
            return chromadb.PersistentClient(path=self.persist_directory)
        return chromadb.HttpClient(host=self.host, port=self.port)

    def _metadata(
        self,
        document: KnowledgeDocument,
        chunk: KnowledgeChunk,
    ) -> dict[str, str | int | float | bool]:
        """Build Chroma-compatible scalar metadata."""

        metadata: dict[str, object] = {
            "document_id": document.id,
            "document_uuid": document.uuid,
            "uploaded_by": document.uploaded_by,
            "original_filename": document.original_filename,
            "file_type": document.file_type,
            "chunk_id": chunk.id,
            "chunk_uuid": chunk.uuid,
            "chunk_index": chunk.chunk_index,
            "content_hash": chunk.content_hash,
            "embedding_model": chunk.embedding_model,
        }
        if chunk.page_number is not None:
            metadata["page_number"] = chunk.page_number
        if chunk.section_title:
            metadata["section_title"] = chunk.section_title
        if chunk.metadata_json:
            metadata["source_metadata"] = chunk.metadata_json

        sanitized: dict[str, str | int | float | bool] = {}
        for key, value in metadata.items():
            if isinstance(value, str | int | float | bool):
                sanitized[key] = value
            else:
                sanitized[key] = json.dumps(value, ensure_ascii=False)
        return sanitized
