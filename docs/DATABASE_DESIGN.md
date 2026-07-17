# Database Design

This document defines the first production-oriented MySQL schema for the AI Customer Service System.

SQL source: `backend/database/init/001_schema.sql`

## Design Principles

- Use MySQL 8.0+, InnoDB, `utf8mb4_unicode_ci`, and foreign keys.
- Keep relational data normalized to 3NF; store flexible operational metadata in JSON only where the shape is event-specific.
- Use `BIGINT UNSIGNED` primary keys for efficient joins and `uuid CHAR(36)` for public API identifiers.
- Preserve audit history for conversations, feedback, usage, and system logs.
- Store vector database references in MySQL, not embedding vectors.
- Support incremental knowledge ingestion through document and chunk content hashes.

## ER Diagram

```mermaid
erDiagram
    users ||--o{ sessions : owns
    users ||--o{ messages : writes
    users ||--o{ knowledge_documents : uploads
    users ||--o{ feedback : submits
    users ||--o{ daily_usage : consumes
    users ||--o{ system_logs : triggers

    sessions ||--o{ messages : contains
    messages ||--o{ messages : parent_of
    messages ||--o{ feedback : receives
    knowledge_documents ||--o{ knowledge_chunks : contains
    knowledge_chunks ||--o{ feedback : cited_by

    users {
        BIGINT id PK
        CHAR uuid UK
        VARCHAR email UK
        VARCHAR password_hash
        VARCHAR full_name
        ENUM role
        ENUM status
        DATETIME last_login_at
        DATETIME created_at
        DATETIME updated_at
        DATETIME deleted_at
    }

    sessions {
        BIGINT id PK
        CHAR uuid UK
        BIGINT user_id FK
        VARCHAR title
        ENUM channel
        ENUM status
        DATETIME last_message_at
        JSON metadata
        DATETIME created_at
        DATETIME updated_at
    }

    messages {
        BIGINT id PK
        CHAR uuid UK
        BIGINT session_id FK
        BIGINT user_id FK
        BIGINT parent_message_id FK
        ENUM role
        LONGTEXT content
        JSON citations
        JSON retrieval_snapshot
        DATETIME created_at
    }

    knowledge_documents {
        BIGINT id PK
        CHAR uuid UK
        BIGINT uploaded_by FK
        VARCHAR original_filename
        ENUM file_type
        CHAR content_hash
        ENUM status
        INT chunk_count
        DATETIME created_at
        DATETIME processed_at
    }

    knowledge_chunks {
        BIGINT id PK
        CHAR uuid UK
        BIGINT document_id FK
        INT chunk_index
        TEXT content
        CHAR content_hash
        VARCHAR vector_id
        VARCHAR embedding_model
        DATETIME created_at
    }

    feedback {
        BIGINT id PK
        CHAR uuid UK
        BIGINT user_id FK
        BIGINT message_id FK
        BIGINT chunk_id FK
        TINYINT rating
        ENUM category
        TEXT comment
        DATETIME created_at
    }

    daily_usage {
        BIGINT id PK
        CHAR uuid UK
        BIGINT user_id FK
        DATE usage_date
        INT message_count
        INT upload_count
        BIGINT prompt_tokens
        BIGINT completion_tokens
        BIGINT embedding_tokens
    }

    system_logs {
        BIGINT id PK
        CHAR uuid UK
        VARCHAR trace_id
        VARCHAR request_id
        BIGINT user_id FK
        ENUM level
        VARCHAR event_type
        VARCHAR source
        JSON payload
        DATETIME created_at
    }
```

## Tables

### users

Stores authenticated users, password hashes, role, and account status.

Key fields:

- `email`: unique login identifier.
- `password_hash`: hashed password only; never store plain text passwords.
- `role`: `customer`, `agent`, or `admin`.
- `status`: supports account locking, disabling, and soft deletion.

Implementation notes:

- ORM mapping: `backend/app/models/user.py`.
- Passwords are stored as bcrypt hashes over a SHA-256 pre-hash with the `bcrypt_sha256$` prefix.
- Registration and login access this table only through `UserRepository` and `UserService`.

Indexes:

- `uq_users_uuid`
- `uq_users_email`
- `idx_users_role_status`
- `idx_users_created_at`

### sessions

Stores customer service conversation sessions.

Key fields:

- `user_id`: session owner.
- `channel`: entry point such as web, API, admin, or integration.
- `status`: active, closed, or archived.
- `last_message_at`: supports fast conversation list ordering.
- `metadata`: optional client, browser, or integration-specific attributes.

Indexes:

- `uq_sessions_uuid`
- `idx_sessions_user_status_last_message`
- `idx_sessions_status_created_at`

Foreign keys:

- `sessions.user_id -> users.id`

Implementation notes:

- ORM mapping: `backend/app/models/session.py`.
- Repository boundary: `backend/app/repositories/session_repository.py`.
- User-facing APIs only expose sessions owned by the authenticated user and ignore soft-deleted rows.

### messages

Stores user, assistant, system, and tool messages.

Key fields:

- `session_id`: owning conversation.
- `user_id`: nullable for assistant, system, and tool messages.
- `parent_message_id`: supports retry, branching, and traceability.
- `citations`: cited document chunks returned to the user.
- `retrieval_snapshot`: retrieval diagnostics for audit and debugging.
- `prompt_tokens`, `completion_tokens`, `latency_ms`: usage and performance metrics.

Indexes:

- `uq_messages_uuid`
- `idx_messages_session_created`
- `idx_messages_user_created`
- `idx_messages_parent`
- `idx_messages_role_created`

Foreign keys:

- `messages.session_id -> sessions.id`
- `messages.user_id -> users.id`
- `messages.parent_message_id -> messages.id`

Implementation notes:

- ORM mapping: `backend/app/models/message.py`.
- Repository boundary: `backend/app/repositories/message_repository.py`.
- Current direct write API accepts `role=user`; assistant, system, and tool messages are reserved for the chat/RAG pipeline.
- Assistant persistence stores model name, token usage, finish reason, citations, and retrieval snapshots through `ChatService`.

### knowledge_documents

Stores uploaded knowledge-base document metadata.

Key fields:

- `file_type`: restricted to `txt`, `md`, and `pdf`.
- `content_hash`: enables duplicate detection and incremental embedding.
- `status`: tracks ingestion lifecycle from upload to ready or failed.
- `storage_path`: object or filesystem location managed by the backend.
- `chunk_count`: denormalized counter for operational efficiency.

Indexes:

- `uq_knowledge_documents_uuid`
- `idx_knowledge_documents_hash`
- `idx_knowledge_documents_status_created`
- `idx_knowledge_documents_uploaded_by_created`
- `idx_knowledge_documents_file_type`

Foreign keys:

- `knowledge_documents.uploaded_by -> users.id`

Implementation notes:

- ORM mapping: `backend/app/models/knowledge_document.py`.
- Repository boundary: `backend/app/repositories/knowledge_document_repository.py`.
- Upload, duplicate content detection, local storage, parsing, chunking, embedding, and vector indexing are implemented in `backend/app/services/knowledge_service.py`.
- Parser failures keep a document row with `status=failed`, `chunk_count=0`, and `error_message`.
- Embedding or vector-store failures keep parsed chunks, mark the document `failed`, and preserve `error_message`.
- Document deletion soft-deletes the document and its chunks, removes corresponding vector records, and retains `storage_path` files for audit.

### knowledge_chunks

Stores parsed document chunks and references to the vector database.

Key fields:

- `document_id`: source document.
- `chunk_index`: stable order within the source document.
- `content`: chunk text used for prompt context and citation display.
- `vector_collection`, `vector_id`: external vector database reference.
- `embedding_model`: model used to create the embedding.
- `content_hash`: supports chunk-level re-embedding avoidance.

Indexes:

- `uq_knowledge_chunks_uuid`
- `uq_knowledge_chunks_document_index`
- `uq_knowledge_chunks_vector_ref`
- `idx_knowledge_chunks_document_created`
- `idx_knowledge_chunks_content_hash`
- `idx_knowledge_chunks_embedding_model`

Foreign keys:

- `knowledge_chunks.document_id -> knowledge_documents.id`

Implementation notes:

- ORM mapping: `backend/app/models/knowledge_chunk.py`.
- Repository boundary: `backend/app/repositories/knowledge_chunk_repository.py`.
- Chunks are created during synchronous upload parsing and store deterministic `content_hash` values.
- `vector_id` is created as a temporary pending reference, then updated after vector-store upsert to `knowledge:<document_uuid>:<chunk_uuid>`.
- Chunk deletion is soft deletion through `deleted_at`; retrieval queries ignore soft-deleted chunks.

### feedback

Stores user feedback for assistant answers and optional cited chunks.

Key fields:

- `message_id`: answer being rated.
- `chunk_id`: nullable cited chunk for citation-specific feedback.
- `rating`: constrained to 1 through 5.
- `category`: structured reason for analytics.
- `citation_snapshot`: preserves citation details even if chunk content changes later.
- `chunk_unique_key`: generated column used to enforce one feedback row per user, message, and optional chunk in MySQL.

Indexes:

- `uq_feedback_uuid`
- `uq_feedback_user_message_chunk`
- `idx_feedback_message_created`
- `idx_feedback_chunk_created`
- `idx_feedback_rating_category`

Foreign keys:

- `feedback.user_id -> users.id`
- `feedback.message_id -> messages.id`
- `feedback.chunk_id -> knowledge_chunks.id`

Implementation notes:

- ORM mapping: `backend/app/models/feedback.py`.
- Repository boundary: `backend/app/repositories/feedback_repository.py`.
- Service boundary: `backend/app/services/feedback_service.py`.
- Public API: `POST /api/v1/messages/{message_uuid}/feedback`.
- The MySQL schema uses a generated `chunk_unique_key`; the ORM stores the same logical key explicitly so SQLite tests can enforce duplicate behavior without MySQL-only generated-column syntax.

### daily_usage

Stores per-user daily counters for quotas, billing-style reporting, and abuse controls.

Key fields:

- `usage_date`: reporting date.
- `message_count`, `assistant_message_count`: conversation counters.
- `upload_count`, `retrieval_count`: knowledge and RAG usage counters.
- `prompt_tokens`, `completion_tokens`, `embedding_tokens`: model usage counters.
- `llm_request_count`, `llm_error_count`: reliability metrics.

Implementation notes:

- ORM mapping: `backend/app/models/daily_usage.py`.
- Repository boundary: `backend/app/repositories/daily_usage_repository.py`.
- `GET /api/v1/users/me/daily-usage` returns zero counters when no row exists for the requested date.
- Chat success increments message, assistant message, retrieval, token, and LLM request counters. Chat generation failures increment `llm_error_count` after rolling back message persistence.

Indexes:

- `uq_daily_usage_uuid`
- `uq_daily_usage_user_date`
- `idx_daily_usage_date`

Foreign keys:

- `daily_usage.user_id -> users.id`

### system_logs

Stores structured operational logs for important backend, AI, database, vector store, and streaming events.

Key fields:

- `trace_id`: correlates a full request or SSE stream.
- `request_id`: correlates a single HTTP request.
- `user_id`: nullable for unauthenticated events.
- `level`: debug, info, warning, error, or critical.
- `event_type`: machine-readable event category.
- `source`: module or subsystem emitting the event.
- `payload`: structured context without secrets.

Indexes:

- `uq_system_logs_uuid`
- `idx_system_logs_trace_id`
- `idx_system_logs_request_id`
- `idx_system_logs_user_created`
- `idx_system_logs_level_created`
- `idx_system_logs_event_created`
- `idx_system_logs_created_at`

Foreign keys:

- `system_logs.user_id -> users.id`

## Foreign Key Delete Strategy

- Users are restricted from physical deletion while dependent business records exist.
- Sessions and messages are restricted from physical deletion to preserve audit history.
- Feedback is preserved when messages exist; chunk references become `NULL` if a chunk is deleted.
- Knowledge chunks are deleted when their source document is physically deleted.
- System logs keep the event and set `user_id` to `NULL` if a user is physically deleted.

Service-layer deletion rules must also remove corresponding vector records when knowledge documents or chunks are deleted.

## Scalability Notes

- Conversation list queries should use `sessions(user_id, status, last_message_at)`.
- Message pagination should use keyset pagination over `messages(session_id, created_at, id)`.
- Knowledge ingestion workers should query `knowledge_documents(status, created_at)`.
- Usage quota checks should upsert by `daily_usage(user_id, usage_date)`.
- Operational dashboards should filter logs by `trace_id`, `request_id`, `level`, `event_type`, and `created_at`.
- Large production deployments can partition `messages`, `system_logs`, and `daily_usage` by time after traffic patterns are known.
- Embedding vectors belong in the vector database; MySQL stores metadata, text chunks, and stable vector identifiers.

## SQL

The executable schema is maintained in:

```text
backend/database/init/001_schema.sql
```
