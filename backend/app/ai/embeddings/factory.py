from __future__ import annotations

from app.ai.embeddings.base import EmbeddingClient
from app.ai.embeddings.deterministic import DeterministicEmbeddingClient
from app.ai.embeddings.openai_compatible import OpenAICompatibleEmbeddingClient
from app.ai.embeddings.volcengine_multimodal import VolcengineMultimodalEmbeddingClient
from app.core.config import Settings


def build_embedding_client(settings: Settings) -> EmbeddingClient:
    """Build the configured embedding client."""

    if settings.embedding_provider == "deterministic":
        return DeterministicEmbeddingClient(model_name=settings.embedding_model)
    if settings.embedding_provider == "volcengine-multimodal":
        return VolcengineMultimodalEmbeddingClient(
            api_base=settings.embedding_api_base,
            api_key=settings.embedding_api_key,
            model_name=settings.embedding_model,
            timeout_seconds=settings.embedding_timeout_seconds,
        )
    return OpenAICompatibleEmbeddingClient(
        api_base=settings.embedding_api_base,
        api_key=settings.embedding_api_key,
        model_name=settings.embedding_model,
        batch_size=settings.embedding_batch_size,
        timeout_seconds=settings.embedding_timeout_seconds,
    )

