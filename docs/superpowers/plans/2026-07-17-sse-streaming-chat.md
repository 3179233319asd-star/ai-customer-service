# SSE Streaming Chat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an authenticated SSE chat endpoint that streams RAG answers token-by-token and persists the final assistant message with citations and retrieval metadata.

**Architecture:** Reuse the existing clean architecture layers. Add streaming to the LLM boundary, expose a streaming RAG orchestration result, and make ChatService own transactional persistence while yielding SSE-ready events to the API layer.

**Tech Stack:** FastAPI `StreamingResponse`, SQLAlchemy async sessions, existing manual RAG pipeline, OpenAI-compatible chat completions, pytest.

## Global Constraints

- Work in place because `D:\Desktop\codex` is not a Git repository.
- Do not introduce LangChain or hide the RAG pipeline.
- Keep business logic out of API routes.
- Use TDD: write failing tests before production code.
- SSE must support timeout, disconnect, cancellation, heartbeat/retry events, and final persistence.

---

### Task 1: LLM Streaming Boundary

**Files:**
- Modify: `backend/app/ai/llm/base.py`
- Modify: `backend/app/ai/llm/deterministic.py`
- Modify: `backend/app/ai/llm/openai_compatible.py`
- Test: `backend/tests/test_rag_answer_module.py`

**Interfaces:**
- Produces: `LLMStreamChunk(content: str = "", model: str | None = None, usage: LLMUsage | None = None, finish_reason: str | None = None)`
- Produces: `LLMClient.stream(...) -> AsyncIterator[LLMStreamChunk]`

- [ ] Write tests expecting deterministic streaming chunks and final usage.
- [ ] Run the focused test and verify it fails because streaming is missing.
- [ ] Add the streaming dataclass and protocol method.
- [ ] Implement deterministic token streaming.
- [ ] Implement OpenAI-compatible SSE parsing for streamed chat completions.
- [ ] Run focused tests and verify they pass.

### Task 2: Streaming RAG Orchestration

**Files:**
- Modify: `backend/app/services/rag_answer_service.py`
- Test: `backend/tests/test_rag_answer_module.py`

**Interfaces:**
- Produces: `RagStreamStart(model_name: str, citations: list[dict[str, object]], retrieval_snapshot: dict[str, object])`
- Produces: `RagStreamDelta(content: str)`
- Produces: `RagStreamEnd(model_name: str, prompt_tokens: int, completion_tokens: int, finish_reason: str | None, citations: list[dict[str, object]], retrieval_snapshot: dict[str, object])`
- Produces: `RagAnswerService.stream_answer(user: User, question: str, history_messages: list[Message])`

- [ ] Write a test proving stream_answer emits metadata, deltas, and final usage while reusing retrieval and prompt builder.
- [ ] Run the focused test and verify it fails because stream_answer is missing.
- [ ] Implement stream_answer with existing retrieval, PromptBuilder, and LLM stream.
- [ ] Run focused tests and verify they pass.

### Task 3: ChatService Streaming Transaction

**Files:**
- Modify: `backend/app/services/chat_service.py`
- Test: `backend/tests/test_chat_module.py`

**Interfaces:**
- Produces: `ChatStreamEvent(event: str, data: dict[str, object])`
- Produces: `ChatService.stream_chat_turn(user: User, session_uuid: str, content: str, heartbeat_seconds: float | None = None, timeout_seconds: float | None = None, is_disconnected: Callable[[], Awaitable[bool]] | None = None)`

- [ ] Write tests for persisted user/assistant messages after a successful stream.
- [ ] Write tests for rollback when streaming answer generation fails.
- [ ] Run focused tests and verify they fail because stream_chat_turn is missing.
- [ ] Implement ChatService stream orchestration, including heartbeat, timeout, disconnect, cancellation, retry metadata, commit, and rollback.
- [ ] Run focused tests and verify they pass.

### Task 4: SSE API Endpoint

**Files:**
- Modify: `backend/app/api/v1/endpoints/sessions.py`
- Test: `backend/tests/test_session_module.py`

**Interfaces:**
- Produces: `POST /api/v1/sessions/{session_uuid}/chat/stream`
- Event format: `event: <name>\ndata: <json>\n\n`
- Headers: `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`

- [ ] Write API tests for authenticated SSE event stream and persisted session detail.
- [ ] Write validation/auth tests for blank content and missing token.
- [ ] Run focused tests and verify they fail because endpoint is missing.
- [ ] Implement endpoint with `StreamingResponse` and dependency-injected ChatService.
- [ ] Run focused tests and verify they pass.

### Task 5: Documentation and Full Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/API_DOCUMENTATION.md`
- Modify: `docs/BACKEND_ARCHITECTURE.md`
- Modify: `docs/AI_ARCHITECTURE.md`
- Modify: `docs/RAG_FLOW.md`

- [ ] Update docs with endpoint, SSE protocol, timeout/disconnect behavior, and persistence semantics.
- [ ] Run `pytest backend/tests -q`.
- [ ] Run `python -m compileall backend`.
- [ ] Self-review changed files for architecture, error handling, and requirement coverage.
