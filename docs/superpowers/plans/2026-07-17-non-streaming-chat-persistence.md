# Non-Streaming Chat Persistence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a non-streaming chat endpoint that persists a user question and its RAG assistant answer in one transaction.

**Architecture:** Add a `ChatService` orchestration layer on top of existing session/message repositories and `RagAnswerService`. Keep FastAPI routes thin and reuse the existing message response schema.

**Tech Stack:** Python, FastAPI, SQLAlchemy async ORM, Pydantic, pytest, in-memory SQLite tests.

## Global Constraints

- Follow Clean Architecture: API, service, repository, model, schema, AI, utils, config remain separated.
- Business logic never belongs in API routes.
- Implement RAG manually and keep core pipeline understandable.
- Streaming is out of scope for this slice.
- No schema changes are required.
- Do not hardcode secrets or credentials.

---

### Task 1: Chat Service Persistence

**Files:**
- Create: `backend/app/services/chat_service.py`
- Modify: `backend/app/repositories/message_repository.py`
- Modify: `backend/app/ai/prompts/prompt_builder.py`
- Modify: `backend/app/services/rag_answer_service.py`
- Test: `backend/tests/test_chat_module.py`

**Interfaces:**
- Consumes: `RagAnswerService.generate_answer(user: User, question: str, history_messages: list[Message]) -> RagAnswerResult`
- Produces: `ChatService.create_chat_turn(user: User, session_uuid: str, content: str) -> ChatTurnResult`

- [ ] **Step 1: Write failing service tests**

Create `backend/tests/test_chat_module.py` with tests for successful persistence, assistant metadata, cross-user rejection, and rollback on RAG failure.

- [ ] **Step 2: Run service tests and verify red**

Run: `pytest backend/tests/test_chat_module.py -q`

Expected: fail because `app.services.chat_service` does not exist.

- [ ] **Step 3: Implement minimal repository support**

Extend `MessageRepository.create` with optional metadata fields:

```python
model_name: str | None = None
prompt_tokens: int = 0
completion_tokens: int = 0
finish_reason: str | None = None
citations: list[dict[str, object]] | None = None
retrieval_snapshot: dict[str, object] | None = None
```

- [ ] **Step 4: Implement `ChatService`**

Create a service that loads the owned session, captures recent history before inserting the new user message, calls RAG generation, persists the assistant message, updates `last_message_at`, commits, and rolls back on failures.

- [ ] **Step 5: Run service tests and verify green**

Run: `pytest backend/tests/test_chat_module.py -q`

Expected: all chat service tests pass.

### Task 2: Chat API Route

**Files:**
- Modify: `backend/app/schemas/session.py`
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/api/v1/endpoints/sessions.py`
- Test: `backend/tests/test_session_module.py`

**Interfaces:**
- Consumes: `ChatService.create_chat_turn`
- Produces: `POST /api/v1/sessions/{session_uuid}/chat`

- [ ] **Step 1: Write failing API tests**

Add tests that post `{"content": "..."}` to the chat route, assert both message payloads are returned, and assert blank content returns `422 VALIDATION_ERROR`.

- [ ] **Step 2: Run API tests and verify red**

Run: `pytest backend/tests/test_session_module.py -q`

Expected: fail with `404` for missing chat route.

- [ ] **Step 3: Add schemas and dependency**

Add `ChatRequest` and `ChatTurnPayload` to `schemas/session.py`. Add `get_chat_service` to `api/deps.py`.

- [ ] **Step 4: Add route**

Add `POST /{session_uuid}/chat` to `sessions.py`, using `ChatService` and returning `ApiResponse[ChatTurnPayload]`.

- [ ] **Step 5: Run API tests and verify green**

Run: `pytest backend/tests/test_session_module.py -q`

Expected: session tests pass.

### Task 3: Documentation And Full Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/API_DOCUMENTATION.md`
- Modify: `docs/BACKEND_ARCHITECTURE.md`
- Modify: `docs/RAG_FLOW.md`

**Interfaces:**
- Consumes: implemented API route and service behavior.
- Produces: synchronized project documentation.

- [ ] **Step 1: Update docs**

Document the new non-streaming chat endpoint, transaction behavior, assistant message persistence, and remaining SSE gap.

- [ ] **Step 2: Run focused tests**

Run: `pytest backend/tests/test_chat_module.py backend/tests/test_session_module.py backend/tests/test_rag_answer_module.py -q`

Expected: all selected tests pass.

- [ ] **Step 3: Run full backend verification**

Run: `pytest backend/tests -q`

Expected: all backend tests pass.

- [ ] **Step 4: Run compile check**

Run: `python -m compileall backend`

Expected: compilation succeeds.

## Self-Review

- Spec coverage: chat endpoint, persistence, rollback, API shape, docs, and tests are covered.
- Placeholder scan: no TBD/TODO placeholders remain.
- Type consistency: `ChatTurnResult`, `ChatRequest`, and `ChatTurnPayload` are named consistently across tasks.
