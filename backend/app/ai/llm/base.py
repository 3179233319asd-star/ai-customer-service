from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


class LLMError(Exception):
    """Raised when LLM completion fails."""


@dataclass(frozen=True)
class LLMUsage:
    """Token usage reported by an LLM provider."""

    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass(frozen=True)
class LLMResponse:
    """Normalized non-streaming LLM completion response."""

    content: str
    model: str
    usage: LLMUsage
    finish_reason: str | None = None


@dataclass(frozen=True)
class LLMStreamChunk:
    """Normalized streaming LLM chunk.

    Providers usually send content deltas first and token usage only in the
    final chunk. Empty content is valid for metadata-only chunks.
    """

    content: str = ""
    model: str | None = None
    usage: LLMUsage | None = None
    finish_reason: str | None = None


class LLMClient(Protocol):
    """Boundary for LLM completion providers."""

    async def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        """Return one complete assistant response for structured chat messages."""

    async def stream(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Yield assistant response chunks for structured chat messages."""
