# API Documentation

## Response Envelope

All JSON APIs return a standard response envelope:

```json
{
  "success": true,
  "code": "OK",
  "message": "OK",
  "data": {},
  "trace_id": "request-trace-id"
}
```

Error responses use the same shape:

```json
{
  "success": false,
  "code": "AUTHENTICATION_REQUIRED",
  "message": "Authentication is required.",
  "data": null,
  "trace_id": "request-trace-id"
}
```

The `X-Trace-Id` response header matches the body `trace_id`. Clients may send `X-Trace-Id`; otherwise the backend generates one.

## Authentication

Protected routes require a JWT bearer token:

```http
Authorization: Bearer <access_token>
```

The backend validates the token with `JWT_SECRET_KEY` and `JWT_ALGORITHM`. Protected user endpoints also resolve the JWT `sub` claim to an active `users.uuid` row.

Public routes:

- `GET /api/v1/health`
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /docs`
- `GET /openapi.json`
- `GET /redoc`

Password storage uses bcrypt over a SHA-256 pre-hash. Plain text passwords and password hashes are never returned by the API.

### POST `/api/v1/auth/register`

Registers a customer account and returns an access token.

Request:

```json
{
  "email": "customer@example.com",
  "password": "StrongPass123!",
  "full_name": "Ada Customer"
}
```

Success response: `201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "User registered.",
  "data": {
    "access_token": "jwt-token",
    "token_type": "bearer",
    "expires_in": 86400,
    "user": {
      "uuid": "user-uuid",
      "email": "customer@example.com",
      "full_name": "Ada Customer",
      "role": "customer",
      "status": "active",
      "last_login_at": null,
      "created_at": "2026-07-17T13:40:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `409 USER_ALREADY_EXISTS`: email already exists.
- `422 VALIDATION_ERROR`: invalid email, password shorter than 8 characters, or invalid field type.

### POST `/api/v1/auth/login`

Authenticates an existing active user and returns an access token.

Request:

```json
{
  "email": "customer@example.com",
  "password": "StrongPass123!"
}
```

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "User authenticated.",
  "data": {
    "access_token": "jwt-token",
    "token_type": "bearer",
    "expires_in": 86400,
    "user": {
      "uuid": "user-uuid",
      "email": "customer@example.com",
      "full_name": "Ada Customer",
      "role": "customer",
      "status": "active",
      "last_login_at": "2026-07-17T13:42:00",
      "created_at": "2026-07-17T13:40:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `401 INVALID_CREDENTIALS`: email or password is wrong. The API intentionally does not reveal which field failed.
- `403 USER_NOT_ACTIVE`: account is locked, disabled, deleted, or soft-deleted.

### POST `/api/v1/auth/logout`

Acknowledges logout for stateless JWT authentication. The current schema does not include a token revocation table, so clients must discard the token.

Success response:

```json
{
  "success": true,
  "code": "OK",
  "message": "User logged out.",
  "data": {
    "revoked": false,
    "message": "Discard the access token on the client."
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/users/me`

Returns the authenticated user's profile.

Success response:

```json
{
  "success": true,
  "code": "OK",
  "message": "User profile loaded.",
  "data": {
    "user": {
      "uuid": "user-uuid",
      "email": "customer@example.com",
      "full_name": "Ada Customer",
      "role": "customer",
      "status": "active",
      "last_login_at": "2026-07-17T13:42:00",
      "created_at": "2026-07-17T13:40:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/users/me/daily-usage`

Returns the authenticated user's daily usage counters. If no row exists for the date, counters are returned as zero.

Optional query:

- `usage_date`: ISO date such as `2026-07-17`; defaults to today.

Success response:

```json
{
  "success": true,
  "code": "OK",
  "message": "Daily usage loaded.",
  "data": {
    "usage": {
      "usage_date": "2026-07-17",
      "message_count": 0,
      "assistant_message_count": 0,
      "upload_count": 0,
      "retrieval_count": 0,
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "embedding_tokens": 0,
      "llm_request_count": 0,
      "llm_error_count": 0
    }
  },
  "trace_id": "request-trace-id"
}
```

## Sessions

All session endpoints require `Authorization: Bearer <access_token>`. Sessions are always scoped to the authenticated user. A session UUID owned by another user is returned as `404 SESSION_NOT_FOUND` to avoid leaking existence.

### POST `/api/v1/sessions`

Creates a conversation session.

Request:

```json
{
  "title": "Billing question",
  "channel": "web"
}
```

Success response: `201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Session created.",
  "data": {
    "session": {
      "uuid": "session-uuid",
      "title": "Billing question",
      "channel": "web",
      "status": "active",
      "message_count": 0,
      "last_message_at": null,
      "created_at": "2026-07-17T13:55:00",
      "updated_at": "2026-07-17T13:55:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

Validation:

- `channel`: one of `web`, `api`, `admin`, or `integration`; defaults to `web`.
- `title`: optional, trimmed, maximum 255 characters; blank becomes `null`.

### GET `/api/v1/sessions`

Lists the authenticated user's non-deleted sessions ordered by latest activity, then newest id.

Optional query:

- `limit`: integer from 1 to 100; defaults to 20.
- `offset`: integer greater than or equal to 0; defaults to 0.

Success response:

```json
{
  "success": true,
  "code": "OK",
  "message": "Sessions loaded.",
  "data": {
    "sessions": [
      {
        "uuid": "session-uuid",
        "title": "Billing question",
        "channel": "web",
        "status": "active",
        "message_count": 1,
        "last_message_at": "2026-07-17T13:56:00",
        "created_at": "2026-07-17T13:55:00",
        "updated_at": "2026-07-17T13:56:00"
      }
    ],
    "total": 1,
    "limit": 20,
    "offset": 0
  },
  "trace_id": "request-trace-id"
}
```

### GET `/api/v1/sessions/{session_uuid}`

Returns one owned session and its messages in chronological order.

Errors:

- `404 SESSION_NOT_FOUND`: session does not exist, is deleted, or belongs to another user.

### POST `/api/v1/sessions/{session_uuid}/messages`

Persists a user-authored message in an owned session. This endpoint does not run RAG generation, retrieval, or stream an assistant response.

Request:

```json
{
  "role": "user",
  "content": "I need help with invoice INV-100."
}
```

Success response: `201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Message appended.",
  "data": {
    "message": {
      "uuid": "message-uuid",
      "role": "user",
      "content": "I need help with invoice INV-100.",
      "user_uuid": "user-uuid",
      "parent_message_uuid": null,
      "model_name": null,
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "latency_ms": null,
      "finish_reason": null,
      "citations": null,
      "created_at": "2026-07-17T13:56:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

Validation:

- `role`: currently only `user` is accepted for direct writes.
- `content`: trimmed, required, maximum 20000 characters.

### POST `/api/v1/sessions/{session_uuid}/chat`

Creates one non-streaming RAG chat turn in an owned session. The backend persists the user question, retrieves knowledge, builds a structured prompt, calls the configured LLM, persists the assistant answer with audit metadata, updates `last_message_at`, and commits once. If answer generation fails, the transaction rolls back so the session does not retain an unanswered user message.

Request:

```json
{
  "content": "Can I get a refund?"
}
```

Success response: `201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Chat turn created.",
  "data": {
    "turn": {
      "user_message": {
        "uuid": "user-message-uuid",
        "role": "user",
        "content": "Can I get a refund?",
        "user_uuid": "user-uuid",
        "parent_message_uuid": null,
        "model_name": null,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "latency_ms": null,
        "finish_reason": null,
        "citations": null,
        "created_at": "2026-07-17T16:20:00"
      },
      "assistant_message": {
        "uuid": "assistant-message-uuid",
        "role": "assistant",
        "content": "Refunds are available within 30 days. [C1]",
        "user_uuid": null,
        "parent_message_uuid": null,
        "model_name": "qwen-plus",
        "prompt_tokens": 1200,
        "completion_tokens": 80,
        "latency_ms": null,
        "finish_reason": "stop",
        "citations": [
          {
            "citation_id": "C1",
            "original_filename": "refund-policy.txt",
            "chunk_uuid": "chunk-uuid",
            "rank": 1,
            "score": 0.93
          }
        ],
        "created_at": "2026-07-17T16:20:02"
      }
    }
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `404 SESSION_NOT_FOUND`: session does not exist, is deleted, or belongs to another user.
- `429 DAILY_LIMIT_EXCEEDED`: authenticated user has reached `DAILY_QUESTION_LIMIT`.
- `422 VALIDATION_ERROR`: `content` is blank, missing, or longer than configured `MAX_QUESTION_LENGTH` characters. The default assignment limit is 500 characters.
- `503 SERVICE_UNAVAILABLE`: retrieval, embedding, vector store, LLM, or database persistence failed.

### POST `/api/v1/sessions/{session_uuid}/chat/stream`

Creates one streaming RAG chat turn in an owned session. The response is `text/event-stream`. The backend saves the user message, streams assistant deltas, then persists the final assistant message with model name, token usage, finish reason, citations, and retrieval snapshot before emitting `done`.

Request:

```json
{
  "content": "Can I get a refund?"
}
```

Response headers:

```http
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
X-Accel-Buffering: no
```

Event sequence:

```text
event: metadata
data: {"retry":3000,"user_message_uuid":"user-message-uuid","model_name":"qwen-plus","citations":[{"citation_id":"C1","original_filename":"refund-policy.txt"}],"retrieval_snapshot":{"returned_count":1}}

event: delta
data: {"content":"Refunds are "}

event: delta
data: {"content":"available within 30 days. [C1]"}

event: done
data: {"assistant_message_uuid":"assistant-message-uuid","model_name":"qwen-plus","prompt_tokens":1200,"completion_tokens":80,"finish_reason":"stop","citations":[{"citation_id":"C1"}],"retrieval_snapshot":{"returned_count":1}}
```

Error event:

```text
event: error
data: {"code":"ServiceUnavailable","message":"Chat stream failed."}
```

Streaming semantics:

- `metadata`: emitted after ownership validation, user-message creation, retrieval, and prompt preparation.
- `delta`: emitted for each assistant content fragment.
- `heartbeat`: reserved protocol event for long-running streams and retry-aware clients.
- `done`: emitted only after the assistant message is persisted and the transaction commits.
- `error`: emitted when a stream failure reaches the API generator. Service-layer failures roll back the transaction so the session does not retain an unanswered user message.

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token before streaming starts.
- `404 SESSION_NOT_FOUND`: session does not exist, is deleted, or belongs to another user.
- `429 DAILY_LIMIT_EXCEEDED`: authenticated user has reached `DAILY_QUESTION_LIMIT`.
- `422 VALIDATION_ERROR`: `content` is blank, missing, or longer than configured `MAX_QUESTION_LENGTH` characters. The default assignment limit is 500 characters.
- `503 SERVICE_UNAVAILABLE`: retrieval, embedding, vector store, LLM streaming, timeout, disconnect, or database persistence failed.

## Feedback

All feedback endpoints require `Authorization: Bearer <access_token>`. Feedback can only be submitted for assistant messages in sessions owned by the authenticated user.

### POST `/api/v1/messages/{message_uuid}/feedback`

Creates feedback for one owned assistant message. Feedback may target the whole answer or one stored citation by passing `citation_id`.

Request:

```json
{
  "rating": 5,
  "category": "helpful",
  "comment": "Clear and useful.",
  "citation_id": null
}
```

Valid categories:

- `helpful`
- `not_helpful`
- `incorrect`
- `unsafe`
- `missing_citation`
- `other`

Success response: `201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Feedback created.",
  "data": {
    "feedback": {
      "uuid": "feedback-uuid",
      "message_uuid": "assistant-message-uuid",
      "rating": 5,
      "category": "helpful",
      "comment": "Clear and useful.",
      "citation_id": null,
      "citation_snapshot": null,
      "created_at": "2026-07-17T17:10:00"
    }
  },
  "trace_id": "request-trace-id"
}
```

Citation-specific feedback stores a snapshot copied from the assistant message's `citations` array:

```json
{
  "rating": 2,
  "category": "missing_citation",
  "citation_id": "C1"
}
```

Errors:

- `400 FEEDBACK_CITATION_NOT_FOUND`: `citation_id` is not present on the assistant message.
- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `404 MESSAGE_NOT_FOUND`: message does not exist, is not an assistant message, or belongs to another user.
- `409 FEEDBACK_ALREADY_EXISTS`: current user already submitted feedback for this message target.
- `422 VALIDATION_ERROR`: invalid rating, category, comment, or citation field.

## Knowledge Base

All knowledge endpoints require `Authorization: Bearer <access_token>`. Uploaded documents are scoped to the authenticated user. Duplicate detection compares SHA-256 content hashes only within that user's non-deleted, non-failed knowledge documents.

### POST `/api/v1/knowledge/documents`

Uploads, stores, parses, chunks, embeds, and indexes a knowledge-base document.

Request:

```http
Content-Type: multipart/form-data
Authorization: Bearer <access_token>
```

Multipart fields:

- `file`: required upload file. Supported extensions are `.txt`, `.md`, and `.pdf`.

Success response: `201 Created`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document uploaded.",
  "data": {
    "document": {
      "uuid": "document-uuid",
      "original_filename": "refund-policy.txt",
      "stored_filename": "generated-name.txt",
      "file_type": "txt",
      "mime_type": "text/plain",
      "storage_path": "backend/storage/uploads/generated-name.txt",
      "file_size_bytes": 512,
      "content_hash": "sha256-hex",
      "status": "ready",
      "chunk_count": 3,
      "parser_version": "manual-parser-v1",
      "error_message": null,
      "created_at": "2026-07-17T14:20:00",
      "updated_at": "2026-07-17T14:20:00",
      "processed_at": "2026-07-17T14:20:00",
      "chunks": [
        {
          "uuid": "chunk-uuid",
          "chunk_index": 0,
          "content": "Refund policy...",
          "content_hash": "sha256-hex",
          "token_count": 42,
          "page_number": null,
          "section_title": null,
          "vector_collection": "customer_service_knowledge",
          "vector_id": "knowledge:document-uuid:chunk-uuid",
          "created_at": "2026-07-17T14:20:00"
        }
      ]
    }
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `400 KNOWLEDGE_FILE_REQUIRED`: missing filename or empty content.
- `400 KNOWLEDGE_FILE_TYPE_NOT_ALLOWED`: extension is not in `ALLOWED_UPLOAD_EXTENSIONS`.
- `400 KNOWLEDGE_FILE_TOO_LARGE`: upload exceeds `MAX_UPLOAD_SIZE_MB`.
- `400 KNOWLEDGE_PARSE_FAILED`: text could not be extracted; the failed document summary is returned in `data.document`.
- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `409 KNOWLEDGE_DOCUMENT_DUPLICATE`: same active content hash already exists for the current user; the existing document summary is returned in `data.document`.
- `503 SERVICE_UNAVAILABLE`: embedding generation, vector indexing, storage, or database persistence failed; indexing failures return the failed document summary in `data.document`.

### DELETE `/api/v1/knowledge/documents/{document_uuid}`

Deletes a knowledge-base document from active retrieval. Requires administrator role.

Authorization: `Bearer <admin_token>` (user must have `role: "admin"`).

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document deleted.",
  "data": {
    "document": {
      "uuid": "document-uuid",
      "original_filename": "refund-policy.txt",
      "status": "ready",
      "chunk_count": 3,
      "chunks": [
        {
          "uuid": "chunk-uuid",
          "chunk_index": 0,
          "vector_id": "knowledge:document-uuid:chunk-uuid"
        }
      ]
    }
  },
  "trace_id": "request-trace-id"
}
```

Deletion semantics:

- The document and chunks are soft-deleted with `deleted_at`.
- Vector records are removed from the configured vector store.
- The uploaded file at `storage_path` is retained for audit.
- Duplicate detection ignores deleted documents, so the same content can be uploaded again.

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `403 PERMISSION_DENIED`: user does not have administrator role.
- `404 KNOWLEDGE_DOCUMENT_NOT_FOUND`: document does not exist or is already deleted.
- `503 SERVICE_UNAVAILABLE`: vector cleanup or database persistence failed.

### GET `/api/v1/knowledge/documents`

Lists knowledge documents owned by the current user, ordered newest first.

Optional query:

- `offset`: integer >= 0; defaults to 0.
- `limit`: integer 1-100; defaults to 20.

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge documents retrieved.",
  "data": {
    "documents": [
      {
        "uuid": "document-uuid",
        "original_filename": "refund-policy.txt",
        "file_type": "txt",
        "mime_type": "text/plain",
        "file_size_bytes": 512,
        "status": "ready",
        "chunk_count": 3,
        "error_message": null,
        "created_at": "2026-07-17T14:20:00",
        "updated_at": "2026-07-17T14:20:00",
        "processed_at": "2026-07-17T14:20:00"
      }
    ],
    "total": 1,
    "limit": 20,
    "offset": 0
  },
  "trace_id": "request-trace-id"
}
```

- List payloads omit chunk details, `stored_filename`, `storage_path`, `content_hash`, and `parser_version`.
- Deleted documents are excluded from the list.

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.

### GET `/api/v1/knowledge/documents/{document_uuid}`

Returns a single knowledge document with full detail including its chunks, owner-only.

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document retrieved.",
  "data": {
    "document": {
      "uuid": "document-uuid",
      "original_filename": "refund-policy.txt",
      "stored_filename": "generated-name.txt",
      "file_type": "txt",
      "mime_type": "text/plain",
      "storage_path": "backend/storage/uploads/generated-name.txt",
      "file_size_bytes": 512,
      "content_hash": "sha256-hex",
      "status": "ready",
      "chunk_count": 3,
      "parser_version": "manual-parser-v1",
      "error_message": null,
      "created_at": "2026-07-17T14:20:00",
      "updated_at": "2026-07-17T14:20:00",
      "processed_at": "2026-07-17T14:20:00",
      "chunks": [
        {
          "uuid": "chunk-uuid",
          "chunk_index": 0,
          "content": "Refund policy...",
          "content_hash": "sha256-hex",
          "token_count": 42,
          "page_number": null,
          "section_title": null,
          "vector_collection": "customer_service_knowledge",
          "vector_id": "knowledge:document-uuid:chunk-uuid",
          "created_at": "2026-07-17T14:20:00"
        }
      ]
    }
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `404 KNOWLEDGE_DOCUMENT_NOT_FOUND`: document does not exist, is deleted, or belongs to another user.

### GET `/api/v1/knowledge/documents/{document_uuid}/status`

Returns a lightweight processing status for an owned document. Does not include chunk details or full document metadata.

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Knowledge document status retrieved.",
  "data": {
    "uuid": "document-uuid",
    "status": "ready",
    "chunk_count": 3,
    "error_message": null,
    "created_at": "2026-07-17T14:20:00",
    "processed_at": "2026-07-17T14:20:00"
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `404 KNOWLEDGE_DOCUMENT_NOT_FOUND`: document does not exist, is deleted, or belongs to another user.

## Health

### GET `/api/v1/health`

Returns API and dependency status.

Example response:

```json
{
  "success": true,
  "code": "OK",
  "message": "Service health checked.",
  "data": {
    "status": "degraded",
    "application": {
      "name": "Enterprise AI Customer Service System",
      "environment": "development",
      "debug": false
    },
    "database": {
      "status": "unavailable"
    }
  },
  "trace_id": "request-trace-id"
}
```

## Admin

All admin endpoints require `Authorization: Bearer <admin_token>` where the authenticated user must have `role: "admin"`. Non-admin users receive `403 PERMISSION_DENIED`.

### GET `/api/v1/admin/sessions`

Lists all non-deleted sessions with owner information, ordered by latest activity.

Optional query:

- `offset`: integer >= 0; defaults to 0.
- `limit`: integer 1-100; defaults to 20.

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Admin sessions retrieved.",
  "data": {
    "sessions": [
      {
        "uuid": "session-uuid",
        "title": "Billing question",
        "channel": "web",
        "status": "active",
        "message_count": 2,
        "owner": {
          "uuid": "user-uuid",
          "email": "customer@example.com",
          "full_name": "Ada Customer"
        },
        "last_message_at": "2026-07-17T16:20:00",
        "created_at": "2026-07-17T13:55:00",
        "updated_at": "2026-07-17T16:20:00"
      }
    ],
    "total": 1,
    "limit": 20,
    "offset": 0
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `403 PERMISSION_DENIED`: user does not have administrator role.

### GET `/api/v1/admin/sessions/{session_uuid}`

Returns session detail with all messages for admin audit.

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Admin session detail retrieved.",
  "data": {
    "session": {
      "uuid": "session-uuid",
      "title": "Billing question",
      "channel": "web",
      "status": "active",
      "message_count": 2,
      "owner": {
        "uuid": "user-uuid",
        "email": "customer@example.com",
        "full_name": "Ada Customer"
      }
    },
    "messages": [
      {
        "uuid": "message-uuid",
        "role": "user",
        "content": "Can I get a refund?",
        "user_email": "customer@example.com",
        "model_name": null,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "finish_reason": null,
        "created_at": "2026-07-17T16:20:00"
      },
      {
        "uuid": "assistant-uuid",
        "role": "assistant",
        "content": "Refunds are available within 30 days.",
        "user_email": null,
        "model_name": "qwen-plus",
        "prompt_tokens": 1200,
        "completion_tokens": 80,
        "finish_reason": "stop",
        "created_at": "2026-07-17T16:20:02"
      }
    ]
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `403 PERMISSION_DENIED`: user does not have administrator role.
- `404 SESSION_NOT_FOUND`: session does not exist or is deleted.

### GET `/api/v1/admin/feedback/stats`

Returns aggregate feedback statistics across all users.

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Feedback statistics retrieved.",
  "data": {
    "total": 42,
    "average_rating": 4.2,
    "rating_distribution": {
      "1": 2,
      "2": 1,
      "3": 5,
      "4": 10,
      "5": 24
    },
    "category_counts": {
      "helpful": 30,
      "not_helpful": 3,
      "incorrect": 4,
      "other": 5
    }
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `403 PERMISSION_DENIED`: user does not have administrator role.

### GET `/api/v1/admin/usage`

Returns aggregate daily usage metrics across all users.

Optional query:

- `from_date`: ISO date filter (inclusive); defaults to all dates.
- `to_date`: ISO date filter (inclusive); defaults to all dates.

Success response: `200 OK`

```json
{
  "success": true,
  "code": "OK",
  "message": "Usage statistics retrieved.",
  "data": {
    "unique_users": 15,
    "message_count": 320,
    "assistant_message_count": 160,
    "upload_count": 12,
    "retrieval_count": 158,
    "prompt_tokens": 450000,
    "completion_tokens": 82000,
    "embedding_tokens": 24000,
    "llm_request_count": 160,
    "llm_error_count": 3
  },
  "trace_id": "request-trace-id"
}
```

Errors:

- `401 AUTHENTICATION_REQUIRED`: missing or invalid bearer token.
- `403 PERMISSION_DENIED`: user does not have administrator role.

## Planned API Groups

- Knowledge: document reindexing and batch operations.
