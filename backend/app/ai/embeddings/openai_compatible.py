from __future__ import annotations

import httpx

from app.ai.embeddings.base import EmbeddingClient, EmbeddingError


class OpenAICompatibleEmbeddingClient(EmbeddingClient):
    """Embedding client for OpenAI-compatible `/embeddings` APIs."""

    def __init__(
        self,
        *,
        api_base: str,
        api_key: str,
        model_name: str,
        batch_size: int,
        timeout_seconds: int,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.model_name = model_name
        self.batch_size = batch_size
        self.timeout_seconds = timeout_seconds

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings in configured batches."""

        embeddings: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            embeddings.extend(await self._embed_batch(batch))
        return embeddings

    async def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Call the provider for one batch and validate the response shape."""

        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {"model": self.model_name, "input": texts}
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(
                    f"{self.api_base}/embeddings",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EmbeddingError("Embedding provider request failed.") from exc

        data = body.get("data")
        if not isinstance(data, list) or len(data) != len(texts):
            raise EmbeddingError("Embedding provider returned an invalid response.")

        ordered = sorted(data, key=lambda item: item.get("index", 0))
        vectors: list[list[float]] = []
        for item in ordered:
            vector = item.get("embedding")
            if not isinstance(vector, list) or not vector:
                raise EmbeddingError("Embedding provider returned an empty vector.")
            vectors.append([float(value) for value in vector])
        return vectors

