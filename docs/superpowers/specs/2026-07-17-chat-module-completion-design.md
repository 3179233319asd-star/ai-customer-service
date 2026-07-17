# Chat Module Completion Design

## Goal

Complete the backend Chat Module without rewriting the existing session, RAG, non-streaming chat, or SSE streaming flows.

## Existing Coverage

- Create Session: implemented through `POST /api/v1/sessions`.
- History: implemented through session detail and bounded prompt history.
- Conversation: implemented through non-streaming and SSE chat endpoints.
- Citation Display: assistant messages already persist and return `citations`.
- Conversation Memory: implemented as bounded recent conversation history via `rag_history_turns`.
- Context Truncation: implemented by `PromptBuilder` through `rag_max_context_tokens`.
- Conversation Persistence: implemented by `ChatService` with transactional user and assistant message writes.
- Asynchronous execution: existing API, service, repository, RAG, LLM, and vector boundaries are async.

## Missing Work

1. Daily Limit and Usage Accounting
   - Before a chat turn starts, check `daily_usage.message_count < settings.daily_question_limit`.
   - On successful chat commit, upsert daily counters for user messages, assistant messages, retrievals, tokens, and LLM requests.
   - On generation failure, increment `llm_error_count` without retaining half-written conversation messages.

2. Feedback
   - Add ORM model, repository, service, schemas, and API endpoint for assistant-message feedback.
   - Endpoint: `POST /api/v1/messages/{message_uuid}/feedback`.
   - Feedback belongs to the authenticated user and can target either the full assistant message or one citation from the assistant message's stored `citations`.
   - Duplicate feedback for the same user, message, and citation target returns conflict.

3. Documentation and Tests
   - Document the completed Chat Module endpoint set.
   - Document citation payloads as display-ready API data.
   - Add tests for daily limit, usage accounting, feedback ownership, duplicate feedback, citation feedback, and prompt memory bounds.

## Design Decisions

- Keep daily quota enforcement in `ChatService`, because it owns chat-turn transaction boundaries.
- Keep usage persistence in `DailyUsageRepository`, using explicit async methods for get-or-create and counter increments.
- Add a `FeedbackService` instead of putting feedback rules in API routes.
- Use stored `Message.citations` for citation feedback snapshots. This avoids joining vector/chunk tables for display-time feedback.
- Preserve rollback semantics: failed chat turns do not leave user messages behind.

## Out of Scope

- Frontend UI.
- Admin feedback analytics.
- Long-term user profile memory.
- Document deletion and vector cleanup.
