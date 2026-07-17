# Knowledge Base Upload Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add authenticated knowledge-base document upload with parsing and chunk persistence.

**Architecture:** Follow the existing FastAPI Clean Architecture layers. Routes stay thin, `KnowledgeService` owns business flow and transactions, repositories isolate SQLAlchemy access, and AI parser/chunker modules keep the RAG ingestion pipeline explicit.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, Pydantic v2, local filesystem storage, `pypdf` for PDF text extraction.

## Global Constraints

- Implement RAG manually; do not use LangChain.
- Load upload size, allowed extensions, storage path, chunk size, overlap, embedding model, and vector collection from settings.
- Use JWT authentication and current-user isolation.
- Use TDD: write failing tests before production code.
- Update README, API docs, backend architecture docs, database docs, and RAG flow docs before completion.

---

### Task 1: Knowledge Upload API Contract

**Files:**
- Create: `backend/tests/test_knowledge_base_module.py`
- Create: `backend/app/schemas/knowledge.py`
- Create: `backend/app/api/v1/endpoints/knowledge.py`
- Modify: `backend/app/api/v1/router.py`
- Modify: `backend/app/api/deps.py`

**Interfaces:**
- Produces: `POST /api/v1/knowledge/documents`
- Produces: `KnowledgeDocumentResponse.from_document(document, chunks=None)`
- Produces: `get_knowledge_service(session, settings) -> KnowledgeService`

- [ ] Write failing tests for unauthenticated upload and successful txt upload.
- [ ] Run targeted pytest and confirm failures are caused by the missing route/service.
- [ ] Add route, schemas, and dependency wiring.
- [ ] Run targeted pytest and move to service failures.

### Task 2: Document Validation and Persistence

**Files:**
- Modify: `backend/app/core/exceptions.py`
- Modify: `backend/app/repositories/knowledge_document_repository.py`
- Create: `backend/app/services/knowledge_service.py`

**Interfaces:**
- Produces: `KnowledgeService.upload_document(user: User, upload_file: UploadFile) -> KnowledgeUploadResult`
- Produces: `KnowledgeDocumentRepository.create(...) -> KnowledgeDocument`
- Produces: `KnowledgeDocumentRepository.get_active_duplicate_for_user(user_id, content_hash) -> KnowledgeDocument | None`

- [ ] Write failing tests for invalid extension, oversize upload, duplicate upload, and cross-user duplicate isolation.
- [ ] Run targeted pytest and confirm expected failures.
- [ ] Implement validation, hashing, storage, duplicate lookup, and document creation.
- [ ] Run targeted pytest and confirm validation/persistence tests pass.

### Task 3: Parser and Chunk Pipeline

**Files:**
- Create: `backend/app/models/knowledge_chunk.py`
- Modify: `backend/app/models/__init__.py`
- Create: `backend/app/repositories/knowledge_chunk_repository.py`
- Create: `backend/app/ai/parsers/document_parser.py`
- Create: `backend/app/ai/chunking/text_chunker.py`
- Modify: `backend/app/services/knowledge_service.py`
- Modify: `backend/requirements.txt`

**Interfaces:**
- Produces: `DocumentParser.parse(path, file_type) -> ParsedDocument`
- Produces: `TextChunker.chunk(text, source_metadata=None) -> list[TextChunk]`
- Produces: `KnowledgeChunkRepository.create_many(document_id, chunks, embedding_model, vector_collection) -> list[KnowledgeChunk]`

- [ ] Write failing tests for markdown chunking and parser failure.
- [ ] Run targeted pytest and confirm expected failures.
- [ ] Implement parser, chunker, chunk model, chunk repository, and service integration.
- [ ] Run targeted pytest and confirm chunking tests pass.

### Task 4: Documentation and Verification

**Files:**
- Modify: `README.md`
- Modify: `backend/README.md`
- Modify: `docs/API_DOCUMENTATION.md`
- Modify: `docs/BACKEND_ARCHITECTURE.md`
- Modify: `docs/DATABASE_DESIGN.md`
- Modify: `docs/RAG_FLOW.md`

- [ ] Update docs with the implemented Knowledge Base module.
- [ ] Run `python -m pytest backend\tests -q`.
- [ ] Run `python -m compileall -q backend\app`.
- [ ] Self-review changed files for architecture, readability, edge cases, and assignment coverage.
