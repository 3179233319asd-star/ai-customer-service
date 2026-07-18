# Backend

FastAPI backend for authentication, session management, knowledge-base ingestion, RAG chat, SSE streaming, citations, and feedback.

## Layout

- `app/api/`: HTTP and SSE endpoint definitions.
- `app/core/`: settings, security, logging, exception mapping.
- `app/db/`: SQLAlchemy engine/session setup and database helpers.
- `app/models/`: SQLAlchemy ORM models.
- `app/schemas/`: Pydantic request and response schemas.
- `app/repositories/`: database query boundaries.
- `app/services/`: business use cases.
- `app/ai/`: document parsing, chunking, embeddings, vector store, retrieval, prompts, LLM client, and RAG orchestration.
- `app/utils/`: shared utility helpers.
- `database/`: initialization SQL and migration assets.
- `tests/`: unit and integration tests.
- `storage/`: local runtime storage for uploaded files and local vector persistence.

Business logic should not be placed in API route modules.

## Runtime

Install dependencies:

```bash
python -m pip install -r backend/requirements.txt
```

Start the API from the repository root:

```bash
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 --reload
```

The backend reads configuration from environment variables or `.env`.

## Implemented Foundation

- `app/main.py`: FastAPI app factory, CORS, middleware, exception handlers, and API router registration.
- `app/core/config.py`: Pydantic Settings configuration loaded from `.env`.
- `app/core/logging.py`: console or JSON logging configuration.
- `app/core/security.py`: JWT bearer token extraction and validation.
- `app/core/middleware.py`: trace id middleware and authentication middleware.
- `app/core/exceptions.py`: application exceptions and standard exception handlers.
- `app/db/session.py`: async SQLAlchemy engine, session dependency, and database health check.
- `app/models/user.py`: SQLAlchemy user model mapped to the `users` table.
- `app/models/daily_usage.py`: SQLAlchemy daily usage model mapped to the `daily_usage` table.
- `app/models/session.py`: SQLAlchemy conversation session model mapped to the `sessions` table.
- `app/models/message.py`: SQLAlchemy message model mapped to the `messages` table.
- `app/models/knowledge_document.py`: SQLAlchemy knowledge document model mapped to the `knowledge_documents` table.
- `app/models/knowledge_chunk.py`: SQLAlchemy knowledge chunk model mapped to the `knowledge_chunks` table.
- `app/repositories/user_repository.py`: user database access boundary.
- `app/repositories/daily_usage_repository.py`: daily usage database access boundary.
- `app/repositories/session_repository.py`: session database access boundary.
- `app/repositories/message_repository.py`: message database access boundary.
- `app/repositories/knowledge_document_repository.py`: knowledge document metadata access boundary.
- `app/repositories/knowledge_chunk_repository.py`: parsed chunk metadata access boundary.
- `app/services/user_service.py`: registration, login, current user, and usage business logic.
- `app/services/session_service.py`: conversation session and user message business logic.
- `app/services/knowledge_service.py`: knowledge upload, validation, storage, parser, chunking, embedding, vector indexing, and transaction orchestration.
- `app/schemas/response.py`: standard response envelope.
- `app/schemas/user.py`: user module request and response contracts.
- `app/schemas/session.py`: session and message request and response contracts.
- `app/schemas/knowledge.py`: knowledge document and chunk response contracts.
- `app/api/v1/endpoints/health.py`: health check API.
- `app/api/v1/endpoints/auth.py`: register, login, and logout APIs.
- `app/api/v1/endpoints/users.py`: profile and daily usage APIs.
- `app/api/v1/endpoints/sessions.py`: session creation, listing, detail, and user message APIs.
- `app/api/v1/endpoints/knowledge.py`: authenticated knowledge document upload API.
- `app/ai/parsers/document_parser.py`: manual txt/md/pdf parser boundary.
- `app/ai/chunking/text_chunker.py`: deterministic chunking boundary.
- `app/ai/embeddings/`: embedding provider interfaces plus OpenAI-compatible and deterministic clients.
- `app/ai/vector_store/`: vector store interfaces plus Chroma and in-memory adapters.
- `app/ai/retrieval/retriever.py`: user-scoped retriever, citation model, top-k filtering, similarity thresholding, and retrieval snapshot.
- `app/ai/prompts/prompt_builder.py`: structured prompt assembly with separated system, business, context, history, and user input sections.
- `app/ai/llm/`: non-streaming and streaming LLM client interfaces plus OpenAI-compatible and deterministic clients.
- `app/services/rag_answer_service.py`: retrieval-to-prompt-to-LLM orchestration.
- `app/services/chat_service.py`: non-streaming and streaming chat-turn persistence and transaction orchestration.

## Health Check

```http
GET /api/v1/health
```

The endpoint is public. It returns `healthy` when the application and database are available, and `degraded` when the API is running but the database ping fails.

## Authentication Middleware

All non-public routes require:

```http
Authorization: Bearer <jwt>
```

The middleware validates the JWT using `JWT_SECRET_KEY` and `JWT_ALGORITHM`, then stores claims on `request.state.token_claims`.
Protected user endpoints resolve `sub` to an active database user.

Public paths:

- `/`
- `/docs`
- `/redoc`
- `/openapi.json`
- `/api/v1/health`
- `/api/v1/auth/register`
- `/api/v1/auth/login`

## User Module

Implemented endpoints:

- `POST /api/v1/auth/register`: create a customer account, hash the password, and issue a JWT.
- `POST /api/v1/auth/login`: verify email and password, update `last_login_at`, and issue a JWT.
- `POST /api/v1/auth/logout`: acknowledge stateless JWT logout; clients discard the token.
- `GET /api/v1/users/me`: return the active authenticated user profile.
- `GET /api/v1/users/me/daily-usage`: return daily usage counters, defaulting to zero when no row exists.

Password hashing uses bcrypt over a SHA-256 pre-hash to avoid bcrypt's 72-byte input limit while preserving bcrypt storage semantics.

## Session Module

Implemented endpoints:

- `POST /api/v1/sessions`: create an authenticated user's conversation session.
- `GET /api/v1/sessions`: list the authenticated user's non-deleted sessions with `limit` and `offset` pagination.
- `GET /api/v1/sessions/{session_uuid}`: return one owned session and its messages.
- `POST /api/v1/sessions/{session_uuid}/messages`: append a user-authored message to an owned session and update `last_message_at`.
- `POST /api/v1/sessions/{session_uuid}/chat`: create one non-streaming RAG chat turn, persisting both the user question and assistant answer atomically.
- `POST /api/v1/sessions/{session_uuid}/chat/stream`: create one SSE streaming RAG chat turn and persist the final assistant answer after streaming completes.

The module maps `sessions` and `messages` ORM models. Direct message appends remain a reusable persistence boundary. Chat endpoints use `ChatService` to run RAG answer generation, stream SSE events, and persist assistant messages with citations and retrieval metadata.

## Knowledge Base Module

Implemented endpoint:

- `POST /api/v1/knowledge/documents`: upload an authenticated user's `.txt`, `.md`, or `.pdf` knowledge document as multipart form data, validate type and size, detect duplicate content hashes for that user, store the file locally, parse text, create deterministic overlapping chunks, persist `knowledge_documents`, persist `knowledge_chunks`, batch-generate embeddings, upsert vectors to Chroma, update chunk vector ids, and return the document with `status=ready`.

The ingestion flow is synchronous for this slice. Parser failures keep a failed document without chunks. Embedding or vector-store failures keep the parsed chunks for auditability, mark the document `failed`, and return `SERVICE_UNAVAILABLE`.

Supported upload settings:

- `UPLOAD_DIRECTORY`: local file storage path.
- `MAX_UPLOAD_SIZE_MB`: maximum upload size.
- `ALLOWED_UPLOAD_EXTENSIONS`: comma-separated extension allow list, currently `.txt,.md,.pdf`.
- `RAG_CHUNK_SIZE` and `RAG_CHUNK_OVERLAP`: deterministic chunk window controls.
- `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_API_BASE`, `EMBEDDING_API_KEY`, `EMBEDDING_BATCH_SIZE`, and `EMBEDDING_TIMEOUT_SECONDS`: embedding provider configuration.
- `VECTOR_STORE_PROVIDER`, `CHROMA_HOST`, `CHROMA_PORT`, and `CHROMA_COLLECTION_NAME`: vector store configuration. Production uses `chroma`; tests use `memory`.

Knowledge upload errors use the standard response envelope:

- `KNOWLEDGE_FILE_REQUIRED`: missing filename or empty content.
- `KNOWLEDGE_FILE_TYPE_NOT_ALLOWED`: unsupported extension.
- `KNOWLEDGE_FILE_TOO_LARGE`: configured size limit exceeded.
- `KNOWLEDGE_DOCUMENT_DUPLICATE`: same active content hash already uploaded by the current user.
- `KNOWLEDGE_PARSE_FAILED`: parser cannot extract usable text; the document remains stored with `status=failed`.
- `SERVICE_UNAVAILABLE`: embedding generation, vector indexing, storage, or database persistence failed.

## RAG Retrieval Foundation

The internal `KnowledgeRetriever` retrieves citation-ready chunks for a user question. It embeds the question, queries the configured vector store, filters by similarity threshold, revalidates ownership and `ready` document status through MySQL, returns top-k `RetrievalItem` records, and includes a `RetrievalSnapshot` for future message persistence.

## RAG Answer Orchestration Foundation

`PromptBuilder` keeps system prompt, business prompt, retrieved context, conversation history, and user input separate. `RagAnswerService` loads an owned session or caller-supplied history, calls the retriever, builds a structured prompt, invokes an LLM client, and returns an answer plus citations and retrieval snapshot.

`ChatService` exposes the implemented non-streaming chat path through `POST /api/v1/sessions/{session_uuid}/chat` and the streaming path through `POST /api/v1/sessions/{session_uuid}/chat/stream`. Both paths write the user question, assistant answer, citations, token usage, finish reason, and retrieval snapshot in one transaction; the streaming path emits SSE `metadata`, `delta`, optional `heartbeat`, `done`, and `error` events.
