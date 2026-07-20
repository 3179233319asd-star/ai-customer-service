"""Tests for intent classification module."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.ai.intent.classifier import (
    ALLOWED_INTENTS,
    FALLBACK_INTENT,
    SKIP_RETRIEVAL_INTENTS,
    IntentClassifier,
    IntentResult,
)
from app.ai.llm.base import LLMClient, LLMResponse, LLMStreamChunk, LLMUsage
from collections.abc import AsyncIterator


class CapturingIntentLLMClient:
    """LLM client that returns a pre-configured intent classification."""

    def __init__(self, intent: str, confidence: float = 0.95) -> None:
        self._intent = intent
        self._confidence = confidence
        self.messages_seen: list[dict[str, str]] = []

    async def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        self.messages_seen = messages
        return LLMResponse(
            content=json.dumps({
                "intent": self._intent,
                "confidence": self._confidence,
            }),
            model=model,
            usage=LLMUsage(prompt_tokens=50, completion_tokens=10),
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
        raise NotImplementedError("Intent classifier does not use streaming.")
        yield


class BrokenJsonLLMClient:
    """LLM client that returns invalid JSON."""

    async def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        return LLMResponse(
            content="invalid{json",
            model=model,
            usage=LLMUsage(prompt_tokens=40, completion_tokens=5),
            finish_reason="stop",
        )

    async def stream(self, *, messages, model, max_tokens, temperature):
        raise NotImplementedError
        yield


class MarkdownWrappedLLMClient:
    """LLM client that wraps JSON in markdown code fences."""

    def __init__(self, intent: str, confidence: float = 0.92) -> None:
        self._intent = intent
        self._confidence = confidence

    async def complete(
        self,
        *,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResponse:
        raw = json.dumps({"intent": self._intent, "confidence": self._confidence})
        return LLMResponse(
            content=f"```json\n{raw}\n```",
            model=model,
            usage=LLMUsage(prompt_tokens=50, completion_tokens=10),
            finish_reason="stop",
        )

    async def stream(self, *, messages, model, max_tokens, temperature):
        raise NotImplementedError
        yield


def test_classify_product_inquiry() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("product_inquiry")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="这个产品有什么功能？")

        assert result.intent == "product_inquiry"
        assert result.confidence == 0.95
        assert result.should_skip_retrieval is False
        assert result.business_prompt_addition is None

        # Verify the prompt includes the question
        user_message = client.messages_seen[1]["content"]
        assert "这个产品有什么功能？" in user_message

    asyncio.run(run())


def test_classify_chitchat_skips_retrieval() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("chitchat")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="你好呀")

        assert result.intent == "chitchat"
        assert result.should_skip_retrieval is True
        assert result.business_prompt_addition is None
        assert "chitchat" in SKIP_RETRIEVAL_INTENTS

    asyncio.run(run())


def test_classify_complaint_has_business_addition() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("complaint")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="你们的服务太差了！")

        assert result.intent == "complaint"
        assert result.should_skip_retrieval is False
        assert result.business_prompt_addition is not None
        assert "empathy" in result.business_prompt_addition.lower()
        assert "escalation" in result.business_prompt_addition.lower()

    asyncio.run(run())


def test_classify_after_sales_has_business_addition() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("after_sales")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="我要退货")

        assert result.intent == "after_sales"
        assert result.business_prompt_addition is not None
        assert "warranty" in result.business_prompt_addition.lower()

    asyncio.run(run())


def test_classify_technical_issue_has_business_addition() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("technical_issue")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="页面打不开了")

        assert result.intent == "technical_issue"
        assert result.business_prompt_addition is not None
        assert "troubleshooting" in result.business_prompt_addition.lower()

    asyncio.run(run())


def test_classify_account_issue_has_business_addition() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("account_issue")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="忘记密码怎么办")

        assert result.intent == "account_issue"
        assert result.business_prompt_addition is not None
        assert "password" in result.business_prompt_addition.lower()

    asyncio.run(run())


def test_classify_logistics_inquiry_has_business_addition() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("logistics_inquiry")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="我的快递到哪了")

        assert result.intent == "logistics_inquiry"
        assert result.business_prompt_addition is not None
        assert "tracking" in result.business_prompt_addition.lower()

    asyncio.run(run())


def test_classify_invalid_json_falls_back() -> None:
    async def run() -> None:
        client = BrokenJsonLLMClient()
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="任意问题")

        assert result.intent == FALLBACK_INTENT
        assert result.confidence == 0.0
        assert result.should_skip_retrieval is False

    asyncio.run(run())


def test_classify_unknown_intent_falls_back() -> None:
    async def run() -> None:
        client = CapturingIntentLLMClient("nonexistent_intent")
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="任意问题")

        assert result.intent == FALLBACK_INTENT
        assert result.confidence == 0.0

    asyncio.run(run())


def test_classify_markdown_wrapped_json() -> None:
    async def run() -> None:
        client = MarkdownWrappedLLMClient("complaint", confidence=0.92)
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="不满意")

        assert result.intent == "complaint"
        assert result.confidence == 0.92

    asyncio.run(run())


def test_intent_result_dict_serialization() -> None:
    result = IntentResult(
        intent="product_inquiry",
        confidence=0.88,
        should_skip_retrieval=False,
        business_prompt_addition="some addition",
    )
    from app.services.rag_answer_service import _intent_to_dict

    d = _intent_to_dict(result)
    assert d == {
        "intent": "product_inquiry",
        "confidence": 0.88,
        "skipped_retrieval": False,
    }
    # Ensure JSON serializable
    json.dumps(d)


def test_classify_llm_error_falls_back() -> None:
    class ErroringLLMClient:
        async def complete(self, *, messages, model, max_tokens, temperature):
            raise RuntimeError("LLM unavailable")

        async def stream(self, *, messages, model, max_tokens, temperature):
            raise NotImplementedError
            yield

    async def run() -> None:
        client = ErroringLLMClient()
        classifier = IntentClassifier(llm_client=client, model="test-model")
        result = await classifier.classify(question="任何问题")

        assert result.intent == FALLBACK_INTENT
        assert result.confidence == 0.0
        assert result.should_skip_retrieval is False
        assert result.business_prompt_addition is None

    asyncio.run(run())


def test_all_seven_intents_are_defined() -> None:
    """Ensure all required 7 intent categories are configured."""
    expected = {
        "product_inquiry",
        "after_sales",
        "chitchat",
        "complaint",
        "technical_issue",
        "account_issue",
        "logistics_inquiry",
    }
    assert set(ALLOWED_INTENTS) == expected
    assert len(ALLOWED_INTENTS) == 7


def test_only_chitchat_skips_retrieval() -> None:
    """Verify only chitchat skips retrieval by default."""
    assert SKIP_RETRIEVAL_INTENTS == {"chitchat"}


def test_classifier_temperature_is_zero() -> None:
    """Classification should use temperature=0 for deterministic output."""
    class TempCheckingLLMClient:
        def __init__(self) -> None:
            self.temperature_seen: float | None = None

        async def complete(
            self, *, messages, model, max_tokens, temperature
        ) -> LLMResponse:
            self.temperature_seen = temperature
            return LLMResponse(
                content=json.dumps({"intent": "product_inquiry", "confidence": 1.0}),
                model=model,
                usage=LLMUsage(),
                finish_reason="stop",
            )

        async def stream(self, *, messages, model, max_tokens, temperature):
            raise NotImplementedError
            yield

    async def run() -> None:
        client = TempCheckingLLMClient()
        classifier = IntentClassifier(llm_client=client, model="test-model")
        await classifier.classify(question="测试")
        assert client.temperature_seen == 0.0

    asyncio.run(run())
