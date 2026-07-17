# Knowledge Document Delete Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add authenticated knowledge document deletion that soft-deletes metadata and chunks, deletes vector records, and keeps uploaded files for audit.

**Architecture:** Keep API handlers thin and put ownership, vector cleanup, transaction handling, and response construction in `KnowledgeService`. Extend the vector-store boundary with deletion so both in-memory tests and Chroma production deployments share the same behavior. Reuse existing soft-delete fields and response envelopes.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy async ORM, pytest, TestClient, in-memory vector store, Chroma HTTP client.

## Global Constraints

- Implement authenticated deletion as `DELETE /api/v1/knowledge/documents/{document_uuid}`.
- Soft-delete `knowledge_documents` and `knowledge_chunks` by setting `deleted_at`.
- Delete vector-store records for active chunk `vector_id` values.
- Keep uploaded files at `storage_path`.
- Preserve user isolation by returning 404 for missing, deleted, or unowned documents.
- Write failing tests before production code.
- The current workspace at `D:\Desktop\codex` is not a Git repository, so commit steps are documented but cannot run until a repository is initialized.

---

## File Structure

- Modify `backend/app/ai/vector_store/base.py`: add `delete_vectors` to the `VectorStore` protocol.
- Modify `backend/app/ai/vector_store/memory.py`: delete vector ids from the process-local collection.
- Modify `backend/app/ai/vector_store/chroma.py`: delete vector ids from the Chroma collection.
- Modify `backend/app/core/exceptions.py`: add `KnowledgeDocumentNotFound`.
- Modify `backend/app/repositories/knowledge_document_repository.py`: add owner-scoped active lookup and document soft delete.
- Modify `backend/app/repositories/knowledge_chunk_repository.py`: add chunk soft delete.
- Modify `backend/app/services/knowledge_service.py`: add `delete_document`.
- Modify `backend/app/api/v1/endpoints/knowledge.py`: add DELETE route.
- Modify `backend/tests/test_knowledge_base_module.py`: add deletion tests and test doubles.
- Modify `docs/API_DOCUMENTATION.md`: document DELETE behavior.
- Modify `docs/DATABASE_DESIGN.md`: update knowledge deletion implementation notes.
- Modify `docs/RAG_FLOW.md`: document vector cleanup impact on retrieval.
- Modify `README.md`: update knowledge-base capability summary.

---

### Task 1: Vector Store Deletion Boundary

**Files:**
- Modify: `backend/app/ai/vector_store/base.py`
- Modify: `backend/app/ai/vector_store/memory.py`
- Modify: `backend/app/ai/vector_store/chroma.py`
- Test: `backend/tests/test_knowledge_base_module.py`

**Interfaces:**
- Consumes: `VectorStore.upsert_chunks(...) -> list[str]`, `VectorStore.query_chunks(...) -> list[VectorSearchHit]`
- Produces: `VectorStore.delete_vectors(self, *, vector_ids: list[str]) -> None`

- [ ] **Step 1: Write the failing in-memory vector deletion test**

Append this import near the top of `backend/tests/test_knowledge_base_module.py`:

```python
import asyncio
from types import SimpleNamespace
```

If `asyncio` is already imported inside a function, keep the top-level import and remove the local function import from the fixture cleanup section only if linting flags it.

Append this test after `CountingEmbeddingClient`:

```python
def test_in_memory_vector_store_deletes_requested_vectors() -> None:
    async def exercise() -> list[str]:
        from app.ai.vector_store.memory import InMemoryVectorStore

        store = InMemoryVectorStore(collection_name="delete-vector-test")
        document = SimpleNamespace(uuid="delete-doc", uploaded_by=456)
        chunks = [
            SimpleNamespace(uuid="chunk-one", content="Refunds are available."),
            SimpleNamespace(uuid="chunk-two", content="Shipping takes three days."),
        ]
        vector_ids = await store.upsert_chunks(
            document=document,
            chunks=chunks,
            embeddings=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
        )

        await store.delete_vectors(vector_ids=[vector_ids[0]])

        hits = await store.query_chunks(
            query_embedding=[1.0, 0.0, 0.0],
            top_k=10,
            user_id=456,
        )
        return [hit.vector_id for hit in hits]

    remaining_vector_ids = asyncio.run(exercise())

    assert "knowledge:delete-doc:chunk-one" not in remaining_vector_ids
    assert "knowledge:delete-doc:chunk-two" in remaining_vector_ids
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
pytest backend/tests/test_knowledge_base_module.py::test_in_memory_vector_store_deletes_requested_vectors -q
```

Expected: FAIL with `AttributeError` or protocol implementation error because `delete_vectors` does not exist.

- [ ] **Step 3: Add the vector store protocol method**

In `backend/app/ai/vector_store/base.py`, add this method to `class VectorStore(Protocol)` after `query_chunks`:

```python
    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        """Delete vectors by id. Missing ids are treated as already deleted."""
```

- [ ] **Step 4: Implement in-memory deletion**

In `backend/app/ai/vector_store/memory.py`, add this method to `InMemoryVectorStore` after `query_chunks`:

```python
    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        """Delete vector ids from the in-memory collection."""

        if not vector_ids:
            return
        collection = self._collections.get(self.collection_name)
        if collection is None:
            return
        for vector_id in vector_ids:
            collection.pop(vector_id, None)
```

- [ ] **Step 5: Implement Chroma deletion**

In `backend/app/ai/vector_store/chroma.py`, add this async method after `query_chunks`:

```python
    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        """Delete vector ids from Chroma."""

        if not vector_ids:
            return
        try:
            await asyncio.to_thread(self._delete_sync, vector_ids)
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreError("Chroma vector delete failed.") from exc
```

Add this sync helper after `_query_sync`:

```python
    def _delete_sync(self, vector_ids: list[str]) -> None:
        """Run the blocking Chroma delete call."""

        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError("chromadb package is not installed.") from exc

        client = chromadb.HttpClient(host=self.host, port=self.port)
        collection = client.get_or_create_collection(name=self.collection_name)
        collection.delete(ids=vector_ids)
```

- [ ] **Step 6: Run test to verify it passes**

Run:

```powershell
pytest backend/tests/test_knowledge_base_module.py::test_in_memory_vector_store_deletes_requested_vectors -q
```

Expected: PASS.

- [ ] **Step 7: Commit when Git is available**

Run:

```powershell
git status --short
```

Expected in the current workspace: `fatal: not a git repository`. If the workspace is initialized as a repository, run:

```powershell
git add backend/app/ai/vector_store/base.py backend/app/ai/vector_store/memory.py backend/app/ai/vector_store/chroma.py backend/tests/test_knowledge_base_module.py
git commit -m "feat: add vector deletion boundary"
```

---

### Task 2: Delete API, Service, and Repositories

**Files:**
- Modify: `backend/app/core/exceptions.py`
- Modify: `backend/app/repositories/knowledge_document_repository.py`
- Modify: `backend/app/repositories/knowledge_chunk_repository.py`
- Modify: `backend/app/services/knowledge_service.py`
- Modify: `backend/app/api/v1/endpoints/knowledge.py`
- Test: `backend/tests/test_knowledge_base_module.py`

**Interfaces:**
- Consumes: `VectorStore.delete_vectors(self, *, vector_ids: list[str]) -> None`
- Produces: `KnowledgeService.delete_document(self, *, user: User, document_uuid: str) -> KnowledgeUploadResult`
- Produces: `DELETE /api/v1/knowledge/documents/{document_uuid}`

- [ ] **Step 1: Write failing API deletion tests**

Append this helper to `backend/tests/test_knowledge_base_module.py` after `upload_document`:

```python
def delete_document(
    client: TestClient,
    access_token: str,
    document_uuid: str,
) -> Response:
    return client.delete(
        f"/api/v1/knowledge/documents/{document_uuid}",
        headers=auth_headers(access_token),
    )
```

Append these tests after duplicate-upload tests:

```python
def test_delete_document_requires_authentication(client: TestClient) -> None:
    response = client.delete("/api/v1/knowledge/documents/not-authenticated")

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["code"] == "AUTHENTICATION_REQUIRED"


def test_delete_owned_document_soft_deletes_and_allows_reupload(
    client: TestClient,
) -> None:
    auth_data = register_user(client, email="delete-owner@example.com")
    content = b"Deleted content can be reuploaded by the same owner."
    upload_response = upload_document(
        client,
        auth_data["access_token"],
        "delete-me.txt",
        content,
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    delete_response = delete_document(
        client,
        auth_data["access_token"],
        document_uuid,
    )
    reupload_response = upload_document(
        client,
        auth_data["access_token"],
        "delete-me-again.txt",
        content,
    )
    repeat_delete_response = delete_document(
        client,
        auth_data["access_token"],
        document_uuid,
    )

    assert delete_response.status_code == 200
    body = delete_response.json()
    assert body["success"] is True
    deleted_document = body["data"]["document"]
    assert deleted_document["uuid"] == document_uuid
    assert deleted_document["status"] == "ready"
    assert len(deleted_document["chunks"]) == deleted_document["chunk_count"]
    assert reupload_response.status_code == 201
    assert repeat_delete_response.status_code == 404
    assert repeat_delete_response.json()["code"] == "KNOWLEDGE_DOCUMENT_NOT_FOUND"


def test_delete_document_is_scoped_to_owner(client: TestClient) -> None:
    owner = register_user(client, email="delete-scope-owner@example.com")
    intruder = register_user(client, email="delete-scope-intruder@example.com")
    upload_response = upload_document(
        client,
        owner["access_token"],
        "private.txt",
        b"Private tenant knowledge.",
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    response = delete_document(
        client,
        intruder["access_token"],
        document_uuid,
    )

    assert response.status_code == 404
    assert response.json()["code"] == "KNOWLEDGE_DOCUMENT_NOT_FOUND"
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
pytest backend/tests/test_knowledge_base_module.py::test_delete_document_requires_authentication backend/tests/test_knowledge_base_module.py::test_delete_owned_document_soft_deletes_and_allows_reupload backend/tests/test_knowledge_base_module.py::test_delete_document_is_scoped_to_owner -q
```

Expected: FAIL with `HTTP_405` or `HTTP_404` because the DELETE route is not implemented.

- [ ] **Step 3: Add the not-found exception**

In `backend/app/core/exceptions.py`, add this class after `KnowledgeDocumentDuplicate`:

```python
class KnowledgeDocumentNotFound(AppException):
    """Raised when a knowledge document is missing or not owned by the user."""

    def __init__(self, message: str = "Knowledge document was not found.") -> None:
        super().__init__(
            code="KNOWLEDGE_DOCUMENT_NOT_FOUND",
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )
```

- [ ] **Step 4: Add repository methods**

In `backend/app/repositories/knowledge_document_repository.py`, add:

```python
    async def get_owned_active_by_uuid(
        self,
        *,
        user_id: int,
        document_uuid: str,
    ) -> KnowledgeDocument | None:
        """Return one non-deleted document owned by a user."""

        result = await self.session.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.uuid == document_uuid,
                KnowledgeDocument.uploaded_by == user_id,
                KnowledgeDocument.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def soft_delete(
        self,
        document: KnowledgeDocument,
        *,
        deleted_at: datetime,
    ) -> KnowledgeDocument:
        """Mark a document deleted without removing audit metadata."""

        document.deleted_at = deleted_at
        await self.session.flush()
        await self.session.refresh(document)
        return document
```

In `backend/app/repositories/knowledge_chunk_repository.py`, add this import:

```python
from datetime import datetime
```

Add this method after `list_by_document`:

```python
    async def soft_delete_many(
        self,
        *,
        chunks: list[KnowledgeChunk],
        deleted_at: datetime,
    ) -> list[KnowledgeChunk]:
        """Mark chunks deleted without removing source text from audit storage."""

        for chunk in chunks:
            chunk.deleted_at = deleted_at
        await self.session.flush()
        for chunk in chunks:
            await self.session.refresh(chunk)
        return chunks
```

- [ ] **Step 5: Add the service method**

In `backend/app/services/knowledge_service.py`, import the new exception:

```python
    KnowledgeDocumentNotFound,
```

Add this method to `KnowledgeService` after `upload_document`:

```python
    async def delete_document(
        self,
        *,
        user: User,
        document_uuid: str,
    ) -> KnowledgeUploadResult:
        """Soft-delete an owned document, its chunks, and external vectors."""

        document = await self.documents.get_owned_active_by_uuid(
            user_id=user.id,
            document_uuid=document_uuid,
        )
        if document is None:
            raise KnowledgeDocumentNotFound()

        chunks = await self.chunks.list_by_document(document_id=document.id)
        vector_ids = [
            chunk.vector_id
            for chunk in chunks
            if chunk.vector_id and not chunk.vector_id.startswith("pending:")
        ]

        try:
            await self.vector_store.delete_vectors(vector_ids=vector_ids)
            deleted_at = self._now()
            await self.chunks.soft_delete_many(chunks=chunks, deleted_at=deleted_at)
            deleted_document = await self.documents.soft_delete(
                document,
                deleted_at=deleted_at,
            )
            await self.session.commit()
            return KnowledgeUploadResult(document=deleted_document, chunks=chunks)
        except VectorStoreError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to delete knowledge vectors.") from exc
        except SQLAlchemyError as exc:
            await self.session.rollback()
            raise ServiceUnavailable("Unable to delete knowledge document.") from exc
```

- [ ] **Step 6: Add the API route**

In `backend/app/api/v1/endpoints/knowledge.py`, add:

```python
@router.delete(
    "/documents/{document_uuid}",
    response_model=ApiResponse[KnowledgeDocumentPayload],
)
async def delete_document(
    document_uuid: str,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    knowledge_service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> ApiResponse[KnowledgeDocumentPayload]:
    """Delete an owned knowledge-base document and its vectors."""

    result = await knowledge_service.delete_document(
        user=current_user,
        document_uuid=document_uuid,
    )
    return ApiResponse.success_response(
        message="Knowledge document deleted.",
        trace_id=getattr(request.state, "trace_id", None),
        data=KnowledgeDocumentPayload(
            document=KnowledgeDocumentResponse.from_document(
                result.document,
                result.chunks,
            ),
        ),
    )
```

- [ ] **Step 7: Run tests to verify they pass**

Run:

```powershell
pytest backend/tests/test_knowledge_base_module.py::test_delete_document_requires_authentication backend/tests/test_knowledge_base_module.py::test_delete_owned_document_soft_deletes_and_allows_reupload backend/tests/test_knowledge_base_module.py::test_delete_document_is_scoped_to_owner -q
```

Expected: PASS.

- [ ] **Step 8: Commit when Git is available**

Run:

```powershell
git status --short
```

Expected in the current workspace: `fatal: not a git repository`. If Git is available, run:

```powershell
git add backend/app/core/exceptions.py backend/app/repositories/knowledge_document_repository.py backend/app/repositories/knowledge_chunk_repository.py backend/app/services/knowledge_service.py backend/app/api/v1/endpoints/knowledge.py backend/tests/test_knowledge_base_module.py
git commit -m "feat: delete knowledge documents"
```

---

### Task 3: Failure and Retrieval Regression Coverage

**Files:**
- Modify: `backend/tests/test_knowledge_base_module.py`
- Modify: `backend/app/services/knowledge_service.py` only if Task 2 behavior needs correction

**Interfaces:**
- Consumes: `KnowledgeService.delete_document(...) -> KnowledgeUploadResult`
- Consumes: `VectorStore.delete_vectors(self, *, vector_ids: list[str]) -> None`
- Produces: Verified rollback on vector cleanup failure and verified retrieval exclusion after deletion

- [ ] **Step 1: Add vector deletion failure test double**

Append this class after `FailingVectorStore`:

```python
class FailingDeleteVectorStore:
    """Test double that indexes normally but fails when vectors are deleted."""

    def __init__(self, collection_name: str) -> None:
        from app.ai.vector_store.memory import InMemoryVectorStore

        self.inner = InMemoryVectorStore(collection_name=collection_name)

    async def upsert_chunks(
        self,
        *,
        document: object,
        chunks: list[object],
        embeddings: list[list[float]],
    ) -> list[str]:
        return await self.inner.upsert_chunks(
            document=document,
            chunks=chunks,
            embeddings=embeddings,
        )

    async def query_chunks(
        self,
        *,
        query_embedding: list[float],
        top_k: int,
        user_id: int | None = None,
    ) -> list[object]:
        return await self.inner.query_chunks(
            query_embedding=query_embedding,
            top_k=top_k,
            user_id=user_id,
        )

    async def delete_vectors(self, *, vector_ids: list[str]) -> None:
        raise RuntimeError("vector delete dependency is unavailable")
```

- [ ] **Step 2: Write failing vector failure rollback test**

Append this test after delete ownership tests:

```python
def test_vector_delete_failure_leaves_document_active(client: TestClient) -> None:
    auth_data = register_user(client, email="delete-vector-failure@example.com")

    from app.api.deps import get_app_settings, get_db_session, get_knowledge_service

    failing_store = FailingDeleteVectorStore(collection_name="delete-failure-test")

    def override_knowledge_service(
        session: AsyncSession = Depends(get_db_session),
        settings: Settings = Depends(get_app_settings),
    ) -> KnowledgeService:
        return KnowledgeService(
            session=session,
            settings=settings,
            vector_store=failing_store,
        )

    client.app.dependency_overrides[get_knowledge_service] = override_knowledge_service
    content = b"Vector deletion failure must not soft-delete this document."
    upload_response = upload_document(
        client,
        auth_data["access_token"],
        "delete-vector-failure.txt",
        content,
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]

    delete_response = delete_document(
        client,
        auth_data["access_token"],
        document_uuid,
    )
    duplicate_response = upload_document(
        client,
        auth_data["access_token"],
        "delete-vector-failure-again.txt",
        content,
    )

    assert delete_response.status_code == 503
    assert delete_response.json()["code"] == "SERVICE_UNAVAILABLE"
    assert duplicate_response.status_code == 409
    assert duplicate_response.json()["code"] == "KNOWLEDGE_DOCUMENT_DUPLICATE"
```

- [ ] **Step 3: Write failing retrieval exclusion test**

Append this test after the vector failure rollback test:

```python
def test_deleted_document_vectors_are_not_returned_to_chat(client: TestClient) -> None:
    auth_data = register_user(client, email="delete-retrieval@example.com")
    upload_response = upload_document(
        client,
        auth_data["access_token"],
        "obsolete-refund-policy.txt",
        (
            b"Obsolete refund policy. Customers can request a secret refund code "
            b"called DELETE-ME-REFUND-CODE."
        ),
    )
    document_uuid = upload_response.json()["data"]["document"]["uuid"]
    delete_response = delete_document(
        client,
        auth_data["access_token"],
        document_uuid,
    )
    session_response = client.post(
        "/api/v1/sessions",
        headers=auth_headers(auth_data["access_token"]),
        json={"title": "Deleted knowledge check"},
    )
    session_uuid = session_response.json()["data"]["session"]["uuid"]

    chat_response = client.post(
        f"/api/v1/sessions/{session_uuid}/chat",
        headers=auth_headers(auth_data["access_token"]),
        json={"content": "What is DELETE-ME-REFUND-CODE?"},
    )

    assert delete_response.status_code == 200
    assert chat_response.status_code == 201
    assistant = chat_response.json()["data"]["turn"]["assistant_message"]
    assert assistant["citations"] == []
    assert assistant["retrieval_snapshot"]["returned_count"] == 0
```

- [ ] **Step 4: Run tests to verify they fail before correction**

Run:

```powershell
pytest backend/tests/test_knowledge_base_module.py::test_vector_delete_failure_leaves_document_active backend/tests/test_knowledge_base_module.py::test_deleted_document_vectors_are_not_returned_to_chat -q
```

Expected: `test_vector_delete_failure_leaves_document_active` may fail until `KnowledgeService.delete_document` wraps unexpected vector delete exceptions. `test_deleted_document_vectors_are_not_returned_to_chat` fails if vector ids are not deleted or chunks are still visible to retrieval.

- [ ] **Step 5: Correct service exception wrapping if needed**

If the vector failure test returns `500 INTERNAL_SERVER_ERROR`, change the vector cleanup block in `KnowledgeService.delete_document` from:

```python
            await self.vector_store.delete_vectors(vector_ids=vector_ids)
```

to:

```python
            try:
                await self.vector_store.delete_vectors(vector_ids=vector_ids)
            except VectorStoreError:
                raise
            except Exception as exc:
                raise VectorStoreError("Vector store deletion failed.") from exc
```

Keep the outer `except VectorStoreError` block from Task 2.

- [ ] **Step 6: Run regression tests to verify they pass**

Run:

```powershell
pytest backend/tests/test_knowledge_base_module.py::test_vector_delete_failure_leaves_document_active backend/tests/test_knowledge_base_module.py::test_deleted_document_vectors_are_not_returned_to_chat -q
```

Expected: PASS.

- [ ] **Step 7: Commit when Git is available**

Run:

```powershell
git status --short
```

Expected in the current workspace: `fatal: not a git repository`. If Git is available, run:

```powershell
git add backend/app/services/knowledge_service.py backend/tests/test_knowledge_base_module.py
git commit -m "test: cover knowledge deletion regressions"
```

---

### Task 4: Documentation and Full Verification

**Files:**
- Modify: `docs/API_DOCUMENTATION.md`
- Modify: `docs/DATABASE_DESIGN.md`
- Modify: `docs/RAG_FLOW.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: `DELETE /api/v1/knowledge/documents/{document_uuid}`
- Produces: Documentation matching shipped API and deletion semantics

- [ ] **Step 1: Update API documentation**

In `docs/API_DOCUMENTATION.md`, under `## Knowledge Base`, add this section after `POST /api/v1/knowledge/documents` errors:

````markdown
### DELETE `/api/v1/knowledge/documents/{document_uuid}`

Deletes an owned knowledge-base document from active retrieval.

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
- `404 KNOWLEDGE_DOCUMENT_NOT_FOUND`: document does not exist, is already deleted, or belongs to another user.
- `503 SERVICE_UNAVAILABLE`: vector cleanup or database persistence failed.
````

Remove the "Knowledge: list, status, and delete documents with vector cleanup" planned API wording and replace it with "Knowledge: list, detail, and status endpoints."

- [ ] **Step 2: Update database documentation**

In `docs/DATABASE_DESIGN.md`, replace:

```markdown
- Document deletion and vector cleanup are not implemented yet.
```

with:

```markdown
- Document deletion soft-deletes the document and its chunks, removes corresponding vector records, and retains `storage_path` files for audit.
```

In the `knowledge_chunks` implementation notes, add:

```markdown
- Chunk deletion is soft deletion through `deleted_at`; retrieval queries ignore soft-deleted chunks.
```

- [ ] **Step 3: Update RAG documentation**

In `docs/RAG_FLOW.md`, add this retrieval rule near the vector retrieval section:

```markdown
Deleted knowledge documents are excluded at both layers: the delete service removes vector records from the vector store, and the SQL hydration step filters out soft-deleted documents and chunks. If vector deletion fails, the document remains active and the API returns `SERVICE_UNAVAILABLE`.
```

- [ ] **Step 4: Update README capability summary**

In `README.md`, update the knowledge-base bullet list so it includes:

```markdown
- Knowledge-base document deletion with chunk soft deletion and vector cleanup.
```

- [ ] **Step 5: Run full focused test suite**

Run:

```powershell
pytest backend/tests/test_knowledge_base_module.py backend/tests/test_retrieval_module.py backend/tests/test_chat_module.py -q
```

Expected: PASS.

- [ ] **Step 6: Run full backend verification**

Run:

```powershell
pytest backend/tests -q
python -m compileall backend
```

Expected: all tests pass and compileall completes without syntax errors.

- [ ] **Step 7: Commit when Git is available**

Run:

```powershell
git status --short
```

Expected in the current workspace: `fatal: not a git repository`. If Git is available, run:

```powershell
git add docs/API_DOCUMENTATION.md docs/DATABASE_DESIGN.md docs/RAG_FLOW.md README.md
git commit -m "docs: document knowledge deletion"
```
