from __future__ import annotations

import httpx

from app.ai.embeddings.base import EmbeddingClient, EmbeddingError


class VolcengineMultimodalEmbeddingClient(EmbeddingClient):
    """Embedding client for Volcengine ARK multimodal `/embeddings/multimodal` API.

    This endpoint uses a different request/response shape than standard OpenAI:
    - Request input: list of {"type": "text", "text": "..."} objects
    - Response data: {"embedding": [...]}  (single object, not a list)
    - The endpoint encodes all inputs together into one embedding.
    """

    def __init__(
        self,
        *,
        api_base: str,
        api_key: str,
        model_name: str,
        timeout_seconds: int,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate one embedding vector per text string.

        The multimodal endpoint returns a single embedding for all inputs
        passed together, so we call it once per text to get per-chunk vectors.
        """

        embeddings: list[list[float]] = []
        for text in texts:
            embeddings.append(await self._embed_one(text))
        return embeddings

    async def _embed_one(self, text: str) -> list[float]:
        """Call the multimodal endpoint for a single text input."""

        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model_name,
            "input": [{"type": "text", "text": text}],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(
                    f"{self.api_base}/embeddings/multimodal",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EmbeddingError("Embedding provider request failed.") from exc

        # Volcengine multimodal response: data is a dict, not a list
        data = body.get("data")
        if not isinstance(data, dict):
            raise EmbeddingError("Embedding provider returned an invalid response.")

        vector = data.get("embedding")
        if not isinstance(vector, list) or not vector:
            raise EmbeddingError("Embedding provider returned an empty vector.")

        return [float(value) for value in vector]
