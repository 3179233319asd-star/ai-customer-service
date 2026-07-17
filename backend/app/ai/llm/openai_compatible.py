from __future__ import annotations

from collections.abc import AsyncIterator
import json

import httpx

from app.ai.llm.base import LLMClient, LLMError, LLMResponse, LLMStreamChunk, LLMUsage


class OpenAICompatibleLLMClient(LLMClient):
    """LLM client for OpenAI-compatible `/chat/completions` APIs."""

    def __init__(
        self,
        *,
        api_base: str,
        api_key: str,
        timeout_seconds: int,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    async def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        """Call the provider and normalize one assistant response."""

        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise LLMError("LLM provider request failed.") from exc

        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMError("LLM provider returned no choices.")

        first_choice = choices[0]
        message = first_choice.get("message", {})
        content = message.get("content")
        if not isinstance(content, str):
            raise LLMError("LLM provider returned an invalid message.")

        usage = body.get("usage") or {}
        return LLMResponse(
            content=content,
            model=str(body.get("model") or model),
            usage=LLMUsage(
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
            ),
            finish_reason=first_choice.get("finish_reason"),
        )

    async def stream(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Stream provider chunks from an OpenAI-compatible API."""

        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                async with client.stream(
                    "POST",
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        chunk = self._parse_stream_line(line=line, fallback_model=model)
                        if chunk is not None:
                            yield chunk
        except httpx.HTTPError as exc:
            raise LLMError("LLM provider streaming request failed.") from exc

    def _parse_stream_line(
        self,
        *,
        line: str,
        fallback_model: str,
    ) -> LLMStreamChunk | None:
        """Parse one Server-Sent Events data line from the provider."""

        stripped = line.strip()
        if not stripped or not stripped.startswith("data:"):
            return None
        data = stripped.removeprefix("data:").strip()
        if data == "[DONE]":
            return None
        try:
            body = json.loads(data)
        except ValueError as exc:
            raise LLMError("LLM provider returned invalid streaming JSON.") from exc

        usage_body = body.get("usage") or {}
        usage = None
        if usage_body:
            usage = LLMUsage(
                prompt_tokens=int(usage_body.get("prompt_tokens") or 0),
                completion_tokens=int(usage_body.get("completion_tokens") or 0),
            )

        content = ""
        finish_reason = None
        choices = body.get("choices") or []
        if choices:
            first_choice = choices[0]
            finish_reason = first_choice.get("finish_reason")
            delta = first_choice.get("delta") or {}
            delta_content = delta.get("content")
            if isinstance(delta_content, str):
                content = delta_content

        if not content and usage is None and finish_reason is None:
            return None
        return LLMStreamChunk(
            content=content,
            model=str(body.get("model") or fallback_model),
            usage=usage,
            finish_reason=finish_reason,
        )
