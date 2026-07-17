from __future__ import annotations

from typing import Protocol


class EmbeddingError(Exception):
    """Raised when text embedding generation fails."""


class EmbeddingClient(Protocol):
    """Boundary for batch text embedding providers."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Return one embedding vector per input text."""

