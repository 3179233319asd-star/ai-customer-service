# Knowledge Base Upload Design

## Goal

Implement the first production-ready knowledge-base ingestion slice: authenticated upload, file validation, duplicate content detection, local storage, document metadata persistence, document parsing, text chunking, and chunk metadata persistence.

## Scope

- Support `.txt`, `.md`, and `.pdf` uploads.
- Store uploaded files under the configured `upload_directory`.
- Detect duplicate content by SHA-256 hash within the authenticated user's active documents.
- Persist document metadata in `knowledge_documents`.
- Persist parsed chunks in `knowledge_chunks`.
- Keep embedding and vector database writes out of this slice, but store stable future vector references on chunks.

## API

`POST /api/v1/knowledge/documents`

The route accepts multipart form data with a single `file` field and requires JWT authentication. Successful responses use the existing `ApiResponse` envelope and return a public document summary including `uuid`, filename, file type, size, hash, status, chunk count, parser version, timestamps, and chunk previews.

Duplicate uploads return `409 KNOWLEDGE_DOCUMENT_DUPLICATE` with the existing document summary. Validation and parsing failures use consistent application exception responses.

## Architecture

- `app/api/v1/endpoints/knowledge.py`: thin FastAPI route for upload handling.
- `app/schemas/knowledge.py`: public response contracts.
- `app/services/knowledge_service.py`: transaction orchestration, storage, validation, parsing, chunking, duplicate checks, and status transitions.
- `app/repositories/knowledge_document_repository.py`: document create, duplicate lookup, status update, and owned listing primitives.
- `app/repositories/knowledge_chunk_repository.py`: chunk create and list primitives.
- `app/models/knowledge_chunk.py`: ORM mapping for `knowledge_chunks`.
- `app/ai/parsers/document_parser.py`: manual parser boundary for txt, md, and pdf.
- `app/ai/chunking/text_chunker.py`: deterministic text chunking with overlap and content hashes.

## Error Handling

- `KNOWLEDGE_FILE_REQUIRED`: missing filename or empty upload content.
- `KNOWLEDGE_FILE_TYPE_NOT_ALLOWED`: extension outside configured allow list.
- `KNOWLEDGE_FILE_TOO_LARGE`: file exceeds configured max size.
- `KNOWLEDGE_DOCUMENT_DUPLICATE`: same active content hash already uploaded by the same user.
- `KNOWLEDGE_PARSE_FAILED`: parser returns no usable text or raises a parser error.
- `SERVICE_UNAVAILABLE`: database or storage failure.

On parser failure after document creation, the document is retained with `status=failed`, `error_message`, and `chunk_count=0`. On database failure before commit, the transaction rolls back and the service attempts to remove the stored file.

## Testing

Tests cover authentication, successful txt/md upload and chunk creation, invalid extension, oversized upload, duplicate detection, cross-user hash isolation, parse failure, and database rollback behavior where practical with the existing SQLite test harness.
