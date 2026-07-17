# Non-Streaming Chat Persistence Design

## Goal

Add a production-safe non-streaming chat turn endpoint that persists both the user question and the RAG assistant answer in one transaction.

## Scope

This slice implements `POST /api/v1/sessions/{session_uuid}/chat`.

It does not implement SSE streaming, cancellation, feedback, or knowledge-document deletion. Those features will build on the persisted assistant message created here.

## API Contract

Request body:

```json
{
  "content": "Can I get a refund?"
}
```

Success response returns both persisted messages:

```json
{
  "turn": {
    "user_message": {},
    "assistant_message": {}
  }
}
```

Both messages use the existing public `MessageResponse` shape. The assistant message includes `model_name`, token counts, finish reason, citations, and later appears in `GET /api/v1/sessions/{session_uuid}` history.

## Architecture

`sessions.py` remains a thin FastAPI route module. It validates HTTP input, resolves the current user, calls a service, and returns the standard `ApiResponse` envelope.

`ChatService` owns the chat-turn business use case:

1. Load the owned, non-deleted session.
2. Load recent history before the new question is inserted.
3. Insert the user message with a content hash.
4. Generate a RAG answer using the existing retrieval, prompt, and LLM orchestration.
5. Insert the assistant message with answer metadata.
6. Update `sessions.last_message_at` to the assistant message timestamp.
7. Commit once.

`RagAnswerService` keeps the public `answer_question` method for existing tests and callers. A small internal method accepts an already loaded conversation history so `ChatService` can avoid duplicating the current question in both conversation history and user input.

## Data Model

No schema changes are required. Existing `messages` columns store:

- `role`: `user` or `assistant`
- `content`
- `content_hash`
- `model_name`
- `prompt_tokens`
- `completion_tokens`
- `finish_reason`
- `citations`
- `retrieval_snapshot`

Assistant messages use `user_id = null`.

## Error Handling

`SESSION_NOT_FOUND` is returned when the session does not exist, is deleted, or belongs to another user.

Retrieval, embedding, vector-store, LLM, or database failures return `SERVICE_UNAVAILABLE`. The chat turn rolls back so a failed answer does not leave an isolated user message.

## Tests

Tests cover:

- successful chat turn persists user and assistant messages in chronological order
- assistant metadata and citations are saved
- session `last_message_at` advances
- cross-user chat attempts return `SESSION_NOT_FOUND`
- RAG failure rolls back the inserted user message
- API request validation and response envelope

## Review Notes

This spec has no placeholders, no schema migration, and keeps the feature narrowly focused on the non-streaming chat persistence slice.
