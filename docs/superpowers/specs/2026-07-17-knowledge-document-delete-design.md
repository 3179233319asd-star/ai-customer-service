# Knowledge Document Delete Design

Date: 2026-07-17

## Context

The knowledge-base upload path already stores document metadata in
`knowledge_documents`, chunk metadata in `knowledge_chunks`, and vector references in
the configured vector store. Both document and chunk models already include
`deleted_at`, and existing duplicate detection and retrieval queries ignore soft-deleted
records.

The next slice adds user-facing document deletion while preserving audit metadata.

## Decision

Implement authenticated document deletion as:

- Soft-delete the owned `knowledge_documents` row by setting `deleted_at`.
- Soft-delete all non-deleted `knowledge_chunks` for the document.
- Delete the corresponding vector records from the configured vector store.
- Keep the uploaded file at `storage_path` for audit and troubleshooting.

## Alternatives Considered

1. Soft-delete database rows and delete vectors, while retaining the stored file.
   This is the selected approach because it matches the current audit-oriented schema
   and prevents deleted content from being retrieved.
2. Soft-delete database rows, delete vectors, and remove the stored file.
   This saves disk space but weakens auditability and can make failure investigation
   harder.
3. Physically delete database rows and vectors.
   This conflicts with the existing soft-delete fields and makes historical citation
   or feedback analysis harder.

## API

Add:

```http
DELETE /api/v1/knowledge/documents/{document_uuid}
```

Behavior:

- Requires `Authorization: Bearer <access_token>`.
- Returns `200 OK` with the deleted document summary.
- Returns `404 KNOWLEDGE_DOCUMENT_NOT_FOUND` when the document does not exist, is
  already deleted, or belongs to another user.
- Returns `503 SERVICE_UNAVAILABLE` if vector cleanup or database persistence fails.

The response reuses the existing `ApiResponse[KnowledgeDocumentPayload]` envelope.
Returned chunks are the chunks that were active before deletion so the client can show
what was removed.

## Service Flow

`KnowledgeService.delete_document(user, document_uuid)`:

1. Load the non-deleted document by UUID and owner.
2. Load its active chunks.
3. Ask the vector store to delete every non-pending `vector_id`.
4. Set `deleted_at` on the chunks and document in one database transaction.
5. Commit and return the document plus the pre-delete chunk snapshot.

Vector cleanup is attempted before the database soft delete. If vector cleanup fails,
the document remains active and the API returns `SERVICE_UNAVAILABLE`. This avoids a
state where the database says deleted while vectors still participate in retrieval.

## Vector Store

Extend the `VectorStore` protocol with:

```python
async def delete_vectors(self, *, vector_ids: list[str]) -> None:
    """Delete vectors by id. Missing ids are treated as already deleted."""
```

Implementations:

- `InMemoryVectorStore`: remove ids from the in-memory collection.
- `ChromaVectorStore`: call Chroma collection deletion for the provided ids.

The service filters out empty and `pending:` ids before calling the vector store.

## Repository Changes

`KnowledgeDocumentRepository`:

- Add an owner-scoped lookup for active documents.
- Add `soft_delete(document, deleted_at)`.

`KnowledgeChunkRepository`:

- Add `soft_delete_many(chunks, deleted_at)`.

All repository methods keep business decisions in `KnowledgeService`.

## Error Handling

- Missing or unowned document uses a new `KnowledgeDocumentNotFound` app exception.
- Vector store exceptions are wrapped as `ServiceUnavailable`.
- SQLAlchemy persistence errors roll back the transaction and return
  `ServiceUnavailable`.

## Testing

Add tests before implementation:

- Deleting requires authentication.
- Deleting an owned ready document returns success and marks the document unavailable
  to duplicate detection.
- Deleted document vectors no longer appear in retrieval-backed chat.
- Another user cannot delete the document and receives 404.
- Re-deleting the same document returns 404.
- Vector-store deletion failure leaves the document active.

## Documentation

Update:

- `docs/API_DOCUMENTATION.md`
- `docs/DATABASE_DESIGN.md`
- `docs/RAG_FLOW.md` or `docs/AI_ARCHITECTURE.md` if the vector cleanup behavior needs
  explicit retrieval documentation.
- `README.md` knowledge-base capability summary.
