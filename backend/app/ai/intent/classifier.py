"""Intent classifier using a lightweight LLM call."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from app.ai.llm.base import LLMClient
from app.ai.prompts.intent_prompts import (
    INTENT_CLASSIFY_SYSTEM_PROMPT,
    INTENT_CLASSIFY_USER_TEMPLATE,
)

IntentLabel = Literal[
    "product_inquiry",
    "after_sales",
    "chitchat",
    "complaint",
    "technical_issue",
    "account_issue",
    "logistics_inquiry",
]

ALLOWED_INTENTS: frozenset[str] = frozenset(
    {
        "product_inquiry",
        "after_sales",
        "chitchat",
        "complaint",
        "technical_issue",
        "account_issue",
        "logistics_inquiry",
    }
)

FALLBACK_INTENT: IntentLabel = "product_inquiry"

# Intents that should skip vector retrieval
SKIP_RETRIEVAL_INTENTS: frozenset[str] = frozenset({"chitchat"})

# Intent-specific business prompt additions
INTENT_BUSINESS_ADDITIONS: dict[str, str] = {
    "after_sales": (
        "The customer is asking about after-sales service. "
        "Prioritize return, exchange, warranty, and refund policy "
        "information. If the request cannot be resolved with the "
        "available knowledge, guide the customer to submit a "
        "service ticket."
    ),
    "complaint": (
        "The customer is expressing dissatisfaction. "
        "Show empathy, acknowledge their frustration, and avoid "
        "defensive language. Provide clear escalation paths. "
        "If the issue cannot be resolved immediately, offer to "
        "connect them with a human agent."
    ),
    "technical_issue": (
        "The customer is reporting a technical problem. "
        "Provide step-by-step troubleshooting guidance when "
        "available. If the knowledge base lacks specific "
        "instructions, suggest the customer describe the exact "
        "error message or behavior for better diagnosis."
    ),
    "account_issue": (
        "The customer has an account-related question. "
        "Never request or expose passwords, API keys, or tokens. "
        "Guide the customer to the account settings page or "
        "password reset flow. For security-sensitive operations, "
        "recommend identity verification steps."
    ),
    "logistics_inquiry": (
        "The customer is asking about shipping or delivery. "
        "Provide order tracking steps and delivery time estimates "
        "based on available knowledge. If real-time tracking is "
        "not available, suggest the customer check their order "
        "confirmation email or contact the shipping carrier."
    ),
}


@dataclass(frozen=True)
class IntentResult:
    """Result of intent classification."""

    intent: IntentLabel
    confidence: float
    should_skip_retrieval: bool
    business_prompt_addition: str | None


class IntentClassifier:
    """Classify customer messages using a lightweight LLM call."""

    def __init__(
        self,
        *,
        llm_client: LLMClient,
        model: str = "qwen-plus",
    ) -> None:
        self._llm_client = llm_client
        self._model = model

    async def classify(self, *, question: str) -> IntentResult:
        """Return the classified intent for a customer question."""

        try:
            response = await self._llm_client.complete(
                messages=[
                    {"role": "system", "content": INTENT_CLASSIFY_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": INTENT_CLASSIFY_USER_TEMPLATE.format(
                            question=question,
                        ),
                    },
                ],
                model=self._model,
                max_tokens=128,
                temperature=0.0,
            )
            intent, confidence = self._parse_response(response.content)
        except Exception:
            intent = FALLBACK_INTENT
            confidence = 0.0

        return IntentResult(
            intent=intent,
            confidence=confidence,
            should_skip_retrieval=intent in SKIP_RETRIEVAL_INTENTS,
            business_prompt_addition=INTENT_BUSINESS_ADDITIONS.get(intent),
        )

    def _parse_response(self, raw: str) -> tuple[IntentLabel, float]:
        """Extract intent and confidence from LLM JSON response."""

        trimmed = raw.strip()
        # Strip markdown code fences if present
        for prefix, suffix in (
            ("```json", "```"),
            ("```", "```"),
        ):
            if trimmed.startswith(prefix):
                trimmed = trimmed[len(prefix):].strip()
                if trimmed.endswith(suffix):
                    trimmed = trimmed[: -len(suffix)].strip()
                break

        try:
            parsed = json.loads(trimmed)
        except json.JSONDecodeError:
            return FALLBACK_INTENT, 0.0

        intent = str(parsed.get("intent", "")).strip()
        confidence = float(parsed.get("confidence", 0.0))

        if intent not in ALLOWED_INTENTS:
            return FALLBACK_INTENT, 0.0

        return intent, max(0.0, min(1.0, confidence))  # type: ignore[return-value]
