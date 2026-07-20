"""Prompt templates for intent classification and follow-up suggestions."""

from __future__ import annotations

INTENT_CLASSIFY_SYSTEM_PROMPT = (
    "You are an intent classifier for a customer service system. "
    "Analyze the user's message and output ONLY a JSON object with "
    "two fields: intent (one of the allowed values below) and "
    "confidence (0.0 to 1.0). "
    "Do not include any other text, markdown, or explanation."
)

INTENT_CLASSIFY_USER_TEMPLATE = """Classify the following customer message into one intent.

Allowed intents and their descriptions:
- product_inquiry: 产品咨询 — asking about product features, pricing, specifications, comparisons
- after_sales: 售后问题 — return, exchange, warranty, refund process, repair
- chitchat: 闲聊 — greetings, small talk, thanks, unrelated conversation
- complaint: 投诉 — expressing dissatisfaction, reporting bad experience, demanding compensation
- technical_issue: 技术问题 — bugs, errors, setup problems, troubleshooting
- account_issue: 账户问题 — login, password, account settings, billing, subscription
- logistics_inquiry: 物流查询 — shipping status, delivery time, tracking number, address change

Customer message: "{question}"

Output:
{{"intent": "<one of the allowed values>", "confidence": <0.0-1.0>}}"""

FOLLOW_UP_SYSTEM_PROMPT = (
    "You are generating follow-up question suggestions for a customer service "
    "conversation. Based on the conversation history and the last AI answer, "
    "suggest 2-3 short questions the user might want to ask next. "
    "Output ONLY a JSON array of strings. Do not include any other text or markdown."
)

FOLLOW_UP_USER_TEMPLATE = """Based on the conversation below, generate 2-3 follow-up questions the user might want to ask next.

Rules:
- Each question must be short, ≤ 25 characters.
- Questions must be related to the conversation topic.
- Do not repeat questions already asked.
- If the conversation is just greetings or chitchat, generate general help questions.
- Use the user's language (Chinese).

Conversation history:
{history}

AI's latest answer:
{answer}

Output:
["follow-up question 1", "follow-up question 2", "follow-up question 3"]"""
