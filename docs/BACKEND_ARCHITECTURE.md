# Backend Architecture

## Layering

The backend follows Clean Architecture boundaries:

- `app/api/`: FastAPI route handlers. Routes validate HTTP input, call services, and return `ApiResponse`.
- `app/schemas/`: Pydantic request and response contracts.
- `app/services/`: business use cases and transaction orchestration.
- `app/repositories/`: SQLAlchemy query boundaries.
- `app/models/`: SQLAlchemy ORM table mappings.
- `app/core/`: settings, security helpers, middleware, logging, and exception mapping.
- `app/db/`: async engine, session factory, and database health helpers.

API modules must stay thin. Password verification, duplicate-user checks, token creation, current-user resolution, and usage lookup live in `UserService`. Session ownership checks, session pagination, message persistence, and transaction orchestration live in `SessionService`. Non-streaming and streaming RAG chat-turn persistence, daily quota checks, and usage increments live in `ChatService`. Knowledge upload validation, duplicate content checks, local file storage, parser execution, chunk generation, embedding, vector indexing, status transitions, and transaction orchestration live in `KnowledgeService`. Assistant-message feedback validation and persistence live in `FeedbackService`.

## Implemented User Module Flow

Registration:

1. `POST /api/v1/auth/register` validates email, password, and optional display name.
2. `UserService.register_user` normalizes email, checks duplicates through `UserRepository`, hashes the password, creates the user, commits the transaction, and issues a JWT.
3. The API returns token metadata and a public `UserProfile`.

Login:

1. `POST /api/v1/auth/login` validates credentials.
2. `UserService.authenticate_user` loads the user, verifies the password hash, enforces active account status, updates `last_login_at`, commits, and issues a JWT.

Protected profile and usage:

1. `AuthenticationMiddleware` validates the bearer token and stores claims on `request.state.token_claims`.
2. `get_current_user` resolves `sub` to an active database user.
3. Profile and daily usage endpoints return public user data and per-day counters.

Logout:

The current system uses stateless access tokens and no token revocation table. `POST /api/v1/auth/logout` acknowledges logout and instructs clients to discard the token.

## Implemented Session Module Flow

Session creation:

1. `POST /api/v1/sessions` validates optional title and channel.
2. `get_current_user` resolves the JWT subject to an active user.
3. `SessionService.create_session` creates a `sessions` row through `SessionRepository` and commits the transaction.

Session listing:

1. `GET /api/v1/sessions` validates `limit` and `offset`.
2. `SessionService.list_sessions` loads only non-deleted sessions owned by the current user, ordered by `COALESCE(last_message_at, created_at)` descending and id descending.
3. `MessageRepository.count_by_sessions` returns per-session message counts for the response summary.

Session detail and message writing:

1. `GET /api/v1/sessions/{session_uuid}` loads a session only when it belongs to the current user; cross-user access returns `SESSION_NOT_FOUND`.
2. `POST /api/v1/sessions/{session_uuid}/messages` accepts only `role=user` and non-blank content.
3. `SessionService.append_user_message` hashes the message content, creates the `messages` row, updates `sessions.last_message_at`, and commits once.

The direct session message endpoint deliberately stops at user-message persistence. Assistant message creation, citations, and SSE streaming are handled by the chat/RAG module.

## Implemented Knowledge Base Flow

Document upload:

1. `POST /api/v1/knowledge/documents` accepts multipart form data with a required `file` field.
2. `get_current_user` resolves the JWT subject to an active user.
3. `KnowledgeService.upload_document` validates filename, extension, non-empty content, and configured size limit.
4. The service computes a SHA-256 content hash and checks `KnowledgeDocumentRepository.get_active_duplicate_for_user` so duplicate detection is isolated per user.
5. The service stores the original bytes under `UPLOAD_DIRECTORY` using a generated filename.
6. A `knowledge_documents` row is created and moved to `parsing`.
7. `DocumentParser` extracts text from txt, md, or pdf input. PDF extraction uses `pypdf`; parsing failures become `KNOWLEDGE_PARSE_FAILED`.
8. `TextChunker` creates deterministic overlapping chunks and preserves markdown heading text as `section_title` metadata.
9. `KnowledgeChunkRepository.create_many` writes `knowledge_chunks` rows with content hashes and temporary vector references.
10. The document is marked `parsed` with `chunk_count`, `parser_version`, parser metadata, and `processed_at`.
11. The document is moved to `embedding`, chunk text is embedded in batches, and the configured vector store upserts the chunks.
12. `KnowledgeChunkRepository.update_vector_ids` replaces temporary vector ids with stable `knowledge:<document_uuid>:<chunk_uuid>` references.
13. The document is marked `ready`, then the transaction commits.

If parsing fails after document creation, the document is retained with `status=failed`, `chunk_count=0`, and `error_message` for auditability. If embedding or vector indexing fails, the parsed chunks are retained, the document is marked `failed`, and the API returns `SERVICE_UNAVAILABLE` with the failed document summary. If database persistence fails, the transaction rolls back and the service attempts to remove the stored file.

Embedding and vector storage remain explicit AI boundaries: `app.ai.embeddings` owns embedding providers, and `app.ai.vector_store` owns Chroma/in-memory vector-store adapters. Retrieval, prompt building, and answer orchestration are handled inside `app.ai.retrieval`, `app.ai.prompts`, and `app.services.rag_answer_service`. Assistant message persistence for both non-streaming and streaming chat turns is handled by `ChatService`.

## Implemented Retrieval Foundation

Internal retrieval:

1. `KnowledgeRetriever.retrieve` accepts the current user, a question, optional `top_k`, and optional `similarity_threshold`.
2. The retriever embeds the normalized question through `EmbeddingClient`.
3. The configured `VectorStore` returns vector candidates ordered by similarity.
4. The retriever applies the similarity threshold and asks `KnowledgeChunkRepository.list_ready_with_documents_by_vector_ids_for_user` to revalidate ownership, document readiness, and soft-deletion state in MySQL.
5. The retriever returns ranked `RetrievalItem` values containing chunk text, score, token count, and citation metadata.
6. `RetrievalSnapshot` captures query, top-k, threshold, candidate count, returned count, embedding model, and vector collection for future `messages.retrieval_snapshot` persistence.

This foundation is consumed by the non-streaming and streaming chat endpoints. Assistant message writes remain owned by `ChatService`.

## Implemented Non-Streaming Chat Flow

Chat turn:

1. `POST /api/v1/sessions/{session_uuid}/chat` validates non-blank customer content and enforces the configured `MAX_QUESTION_LENGTH` limit.
2. `ChatService.create_chat_turn` loads the owned, non-deleted session and returns `SESSION_NOT_FOUND` for missing or cross-user access.
3. The service checks today's `daily_usage.message_count` against `DAILY_QUESTION_LIMIT`.
4. The service loads recent history before inserting the current question, then writes the user message with a SHA-256 content hash.
5. `RagAnswerService.generate_answer` embeds the question, retrieves user-scoped knowledge chunks, builds the structured prompt, and calls the configured LLM client.
6. The service writes the assistant message with model name, token usage, finish reason, citations, and retrieval snapshot.
7. The service updates `sessions.last_message_at`, increments daily usage counters, and commits once.

If retrieval, embedding, vector storage, LLM completion, or persistence fails, the service rolls the transaction back so the session does not retain an unanswered user message. LLM failures are counted in `daily_usage.llm_error_count` after rollback.

## Implemented SSE Streaming Chat Flow

Streaming chat turn:

1. `POST /api/v1/sessions/{session_uuid}/chat/stream` validates non-blank customer content, enforces the configured `MAX_QUESTION_LENGTH` limit, and returns `text/event-stream`.
2. The API route stays thin: it delegates to `ChatService.stream_chat_turn` and encodes service events as SSE frames.
3. `ChatService` validates session ownership, checks daily quota, loads recent history, writes the user message, and starts `RagAnswerService.stream_answer`.
4. `RagAnswerService` performs retrieval, builds the same structured prompt used by non-streaming answers, emits metadata, streams LLM deltas through `LLMClient.stream`, and returns final usage metadata.
5. `ChatService` aggregates deltas, writes the assistant message with citations and retrieval snapshot, updates `sessions.last_message_at`, commits once, then emits `done`.

The SSE protocol emits `metadata`, `delta`, `heartbeat`, `done`, and `error` events. Timeout, client disconnect, cancellation, retrieval failure, LLM streaming failure, and database failure roll back the transaction before the service reports failure. Successful streams increment daily usage counters before `done` is emitted.

## Implemented Feedback Flow

Feedback:

1. `POST /api/v1/messages/{message_uuid}/feedback` validates rating, category, optional comment, and optional `citation_id`.
2. `FeedbackService.create_feedback` loads the target message only when its session belongs to the current user.
3. Feedback is accepted only for assistant messages.
4. When `citation_id` is provided, the service copies the matching item from `messages.citations` into `feedback.citation_snapshot`.
5. The service rejects duplicate feedback for the same user, assistant message, and feedback target.
6. The feedback row commits through `FeedbackRepository`.
