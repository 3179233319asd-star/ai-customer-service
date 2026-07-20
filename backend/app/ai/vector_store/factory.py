from __future__ import annotations

from app.ai.vector_store.base import VectorStore
from app.ai.vector_store.chroma import ChromaVectorStore
from app.ai.vector_store.memory import InMemoryVectorStore
from app.core.config import Settings


def build_vector_store(settings: Settings) -> VectorStore:
    """Build the configured vector store adapter."""

    if settings.vector_store_provider == "memory":
        return InMemoryVectorStore(collection_name=settings.chroma_collection_name)
    return ChromaVectorStore(
        host=settings.chroma_host,
        port=settings.chroma_port,
        collection_name=settings.chroma_collection_name,
        persist_directory=settings.chroma_persist_directory,
    )
