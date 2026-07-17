from __future__ import annotations

from hashlib import sha256

from app.ai.embeddings.base import EmbeddingClient


class DeterministicEmbeddingClient(EmbeddingClient):
    """Offline deterministic embeddings for tests and local development."""

    def __init__(self, *, model_name: str, dimensions: int = 16) -> None:
        self.model_name = model_name
        self.dimensions = dimensions

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Return stable pseudo-embeddings derived from content hashes."""

        return [self._embed_text(text) for text in texts]

    def _embed_text(self, text: str) -> list[float]:
        """Map text deterministically into a small numeric vector."""

        digest = sha256(text.encode("utf-8")).digest()
        values = [
            ((digest[index % len(digest)] / 255.0) * 2.0) - 1.0
            for index in range(self.dimensions)
        ]
        magnitude = sum(value * value for value in values) ** 0.5
        if magnitude == 0:
            return values
        return [value / magnitude for value in values]

