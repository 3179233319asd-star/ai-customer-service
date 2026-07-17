from __future__ import annotations

from app.ai.llm.base import LLMClient
from app.ai.llm.deterministic import DeterministicLLMClient
from app.ai.llm.openai_compatible import OpenAICompatibleLLMClient
from app.core.config import Settings


def build_llm_client(settings: Settings) -> LLMClient:
    """Build the configured non-streaming LLM client."""

    if settings.llm_provider == "deterministic":
        return DeterministicLLMClient()
    return OpenAICompatibleLLMClient(
        api_base=settings.llm_api_base,
        api_key=settings.llm_api_key,
        timeout_seconds=settings.llm_timeout_seconds,
    )
