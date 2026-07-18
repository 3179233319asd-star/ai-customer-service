# Business Flow

## User Flow

1. A customer registers or logs in and receives a JWT access token.
2. The customer creates a conversation session.
3. The customer uploads txt, md, or pdf knowledge documents. The backend validates, stores, parses, chunks, embeds, indexes, and marks each document `ready` or `failed`.
4. The customer asks a question in an owned session. Chat questions are trimmed, must be non-empty, and must not exceed `MAX_QUESTION_LENGTH` characters. The default assignment limit is 500.
5. The backend checks the daily quota from `DAILY_QUESTION_LIMIT`, loads recent conversation history, retrieves relevant owned knowledge chunks, builds a structured prompt, and calls the configured LLM.
6. For streaming chat, the backend emits SSE `metadata`, `delta`, optional `heartbeat`, and `done` events. For non-streaming chat, it returns the completed user and assistant messages in one JSON response.
7. The assistant answer is persisted with citations, token usage, finish reason, and retrieval snapshot.
8. The customer can review session history and submit feedback for an assistant answer or a specific citation.

## Empty Retrieval Flow

If retrieval returns no relevant chunks, `PromptBuilder` marks the retrieved context as empty and instructs the LLM to state that the knowledge base does not contain the answer. The assistant should avoid unsupported claims and suggest clarification or human escalation when useful.

## Knowledge Deletion Flow

An administrator can delete a knowledge document. The backend removes vector records from the configured vector store, soft-deletes document and chunk metadata, and retains the uploaded file for audit. Deleted documents are excluded from later retrieval and duplicate detection.

## Admin Flow

Administrators can:

- List all user sessions and inspect session details.
- View aggregate feedback statistics.
- View aggregate daily usage metrics.

The current backend exposes these admin APIs. A browser-based admin dashboard remains frontend work.
