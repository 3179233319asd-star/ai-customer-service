# Enterprise AI Customer Service System

Production-oriented AI customer service system for the coding assignment.

## Scope

This repository is structured for a full-stack application:

- `backend/`: FastAPI, SQLAlchemy, MySQL, Chroma, manual RAG pipeline, chat APIs, and SSE streaming.
- `frontend/`: Vue3, TypeScript, Pinia, Element Plus.
- `docs/`: API, database, AI architecture, RAG flow, deployment, and business process documentation.
- `scripts/`: development, database, knowledge-base, and quality automation.
- `config/`: environment-driven prompt and RAG configuration templates.
- `docker/`: container and compose assets.

## Architecture Principles

- Keep AI pipeline modules separate from business services.
- Keep API routes thin; business logic belongs in services.
- Keep database access in repositories.
- Load all secrets and runtime configuration from environment variables.
- Implement RAG manually so parsing, chunking, embedding, retrieval, prompt construction, citation, and streaming remain understandable.

## Current Status

The backend scaffold, database schema, health check, authentication middleware, user module, session management foundation, knowledge-base ingestion, listing, detail, status, deletion slices, internal RAG retrieval, answer orchestration, non-streaming chat persistence, SSE streaming chat, daily chat quota accounting, and feedback submission are implemented. The user module includes registration, login, JWT issuance, password hashing, current profile, stateless logout acknowledgement, daily usage lookup, validation, and consistent error responses. The session module includes authenticated session creation, session list pagination, session detail, user isolation, and user message persistence. The knowledge-base module includes authenticated txt/md/pdf upload, extension and size validation, duplicate content hash detection, local file storage, document parsing, deterministic chunking, `knowledge_documents` persistence, `knowledge_chunks` persistence, batch embedding generation, Chroma vector writes, `ready` status transition, paginated document listing, full document detail with chunks, lightweight status polling, and admin-only document deletion with chunk soft deletion and vector cleanup. The retrieval foundation embeds user questions, queries vector candidates, enforces user isolation through MySQL chunk/document lookup, applies top-k and similarity thresholds, and returns citation-ready chunks with a retrieval snapshot. The answer-orchestration foundation builds structured prompts, preserves recent conversation history, and supports non-streaming and streaming LLM clients. Chat endpoints persist user questions and assistant answers, including citations, token usage, finish reason, and retrieval snapshot, in one transaction; the streaming endpoint emits SSE `metadata`, `delta`, `heartbeat`, `done`, and `error` events. Feedback APIs allow users to rate owned assistant messages and citation-specific answers.

The frontend chat workbench is now implemented in `frontend/` with login, guarded routing, session history, cancellable POST SSE chat, citations, feedback, and Playwright E2E coverage. Run it with `cd frontend && npm run dev`, and verify with `npm run lint`, `npm run test:unit`, `npm run build`, and `npm run test:e2e`.

Next backend areas remain: production hardening and deployment polish.

## Quick Start with Docker

```bash
cp .env.example .env
# Edit .env with your LLM and embedding API keys
docker compose up -d
```

The backend will be available at `http://localhost:8000`, the API docs at `http://localhost:8000/docs`.

## Environment

Copy `.env.example` to `.env` and replace placeholder values before running any service.
