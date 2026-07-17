from __future__ import annotations

from collections.abc import AsyncIterator

from app.ai.llm.base import LLMClient, LLMResponse, LLMStreamChunk, LLMUsage


class DeterministicLLMClient(LLMClient):
    """Offline LLM client for deterministic tests and local development."""

    async def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        """Return a stable answer without calling an external provider."""

        user_messages = [
            message["content"]
            for message in messages
            if message.get("role") == "user" and message.get("content")
        ]
        question = user_messages[-1] if user_messages else "the question"
        return LLMResponse(
            content=(
                "The knowledge base does not contain enough information to "
                f"answer: {question}"
            ),
            model=model,
            usage=LLMUsage(
                prompt_tokens=sum(len(message.get("content", "").split()) for message in messages),
                completion_tokens=12,
            ),
            finish_reason="stop",
        )

    async def stream(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Yield a stable answer in small chunks without external calls."""

        response = await self.complete(
            messages=messages,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        words = response.content.split(" ")
        for index, word in enumerate(words):
            suffix = " " if index < len(words) - 1 else ""
            yield LLMStreamChunk(content=f"{word}{suffix}")
        yield LLMStreamChunk(
            model=response.model,
            usage=response.usage,
            finish_reason=response.finish_reason,
        )
