# Chat Module Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the backend Chat Module by adding daily quota enforcement, usage accounting, feedback APIs, and documentation for citations and bounded memory.

**Architecture:** Preserve the current Clean Architecture structure. `ChatService` owns chat-turn quota and usage updates, `DailyUsageRepository` owns counter persistence, and a new `FeedbackService` owns feedback business rules.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, Pydantic, pytest, existing manual RAG pipeline.

## Global Constraints

- Work in place because `D:\Desktop\codex` is not a Git repository.
- Do not rewrite existing chat/session/RAG flows.
- All new repository, service, and API logic must be async.
- Business rules stay out of API routes.
- Use TDD: each new behavior gets a failing test before implementation.

---

### Task 1: Daily Limit and Usage Accounting

**Files:**
- Modify: `backend/app/repositories/daily_usage_repository.py`
- Modify: `backend/app/services/chat_service.py`
- Modify: `backend/app/core/exceptions.py`
- Test: `backend/tests/test_chat_module.py`
- Test: `backend/tests/test_session_module.py`

**Interfaces:**
- Produces: `DailyLimitExceeded`
- Produces: `DailyUsageRepository.increment_chat_success(...)`
- Produces: `DailyUsageRepository.increment_llm_error(...)`

- [ ] Write failing service tests for successful counter increments.
- [ ] Write failing service/API tests for daily limit rejection.
- [ ] Add repository upsert/increment methods.
- [ ] Add chat quota checks before persisting the user message.
- [ ] Add success usage increments inside the same commit as chat persistence.
- [ ] Add LLM error counter increment after rollback on generation failure.
- [ ] Run focused chat/session tests.

### Task 2: Feedback Domain

**Files:**
- Create: `backend/app/models/feedback.py`
- Create: `backend/app/repositories/feedback_repository.py`
- Create: `backend/app/services/feedback_service.py`
- Create: `backend/app/schemas/feedback.py`
- Create: `backend/app/api/v1/endpoints/feedback.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/api/v1/router.py`
- Modify: `backend/app/core/exceptions.py`
- Test: `backend/tests/test_feedback_module.py`

**Interfaces:**
- Produces: `POST /api/v1/messages/{message_uuid}/feedback`
- Produces: `FeedbackService.create_feedback(...)`

- [ ] Write failing API tests for assistant-message feedback.
- [ ] Write failing tests for cross-user denial and duplicate conflict.
- [ ] Write failing tests for citation-specific feedback snapshots.
- [ ] Add model/repository/service/schema/endpoint.
- [ ] Register model and router.
- [ ] Run focused feedback tests.

### Task 3: Citation, Memory, and Documentation Verification

**Files:**
- Modify: `docs/API_DOCUMENTATION.md`
- Modify: `docs/BACKEND_ARCHITECTURE.md`
- Modify: `docs/AI_ARCHITECTURE.md`
- Modify: `docs/RAG_FLOW.md`
- Modify: `README.md`
- Test: `backend/tests/test_rag_answer_module.py`
- Test: `backend/tests/test_session_module.py`

- [ ] Add tests documenting bounded prompt history and returned citation display payloads.
- [ ] Update docs for completed Chat Module requirements.
- [ ] Run `pytest backend/tests -q`.
- [ ] Run `python -m compileall backend`.
