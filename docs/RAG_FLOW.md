# RAG Flow

## Implemented Ingestion Flow

Uploaded document -> authenticate user -> validate extension and size -> calculate SHA-256 hash -> reject duplicate active content for the same user -> store file locally -> create `knowledge_documents` row -> parse txt/md/pdf -> chunk text -> store `knowledge_chunks` rows -> mark document `parsed` -> batch embedding -> vector DB upsert -> update chunk vector ids -> mark document `ready`.

Embedding uses an explicit provider boundary. Production defaults to an OpenAI-compatible `/embeddings` client; tests and offline development can use the deterministic provider. Vector indexing uses a vector-store boundary with Chroma for production and an in-memory adapter for tests.

Parser failures mark the document `failed` with an `error_message` and no chunks. Embedding or vector-store failures mark the document `failed` while retaining parsed chunks for auditability. Database failures roll back the transaction.

## Implemented Retrieval Foundation

Question -> normalize input -> embed query -> vector-store search -> apply similarity threshold -> revalidate chunk ownership and ready document status in MySQL -> rank top-k chunks -> build citation metadata -> return retrieval snapshot.

The retriever returns internal `RetrievalItem` records with chunk content, score, rank, token count, and citation metadata. The snapshot records query text, top-k, threshold, candidate count, returned count, embedding model, and vector collection for future message audit fields.

Deleted knowledge documents are excluded at both layers: the delete service removes vector records from the vector store, and the SQL hydration step filters out soft-deleted documents and chunks. If vector deletion fails, the document remains active and the API returns `SERVICE_UNAVAILABLE`.

## Implemented Answer Orchestration Foundation

Question -> load recent conversation history -> build structured prompt sections with empty-retrieval fallback, overflow markers, contradiction guidance, and token limits -> call LLM client -> return answer text or streaming deltas, citations, and retrieval snapshot.

Prompt assembly keeps system instructions, business instructions, retrieved context, recent history, and user input separate. `RagAnswerService` exposes both complete-answer and streaming-answer orchestration; `ChatService` owns persistence.

## Implemented Non-Streaming Chat Persistence

Session chat request -> validate ownership -> check daily question limit -> load history before the new question -> persist user message -> run RAG answer orchestration -> persist assistant message with citations, token usage, finish reason, and retrieval snapshot -> update session `last_message_at` -> increment daily usage counters -> commit once.

The chat service rolls back the transaction if answer generation or persistence fails, preventing isolated unanswered user messages.

## Implemented SSE Chat Streaming

Session streaming chat request -> validate ownership -> check daily question limit -> load history before the new question -> persist user message -> retrieve knowledge -> build structured prompt -> emit `metadata` with citations and retrieval snapshot -> stream LLM `delta` chunks -> aggregate assistant text -> persist assistant message with token usage, finish reason, citations, and retrieval snapshot -> update session `last_message_at` -> increment daily usage counters -> commit once -> emit `done`.

The streaming path uses `LLMClient.stream` and the same RAG retrieval/prompt pipeline as non-streaming answers. Timeout, cancellation, disconnect, retrieval failure, embedding failure, vector-store failure, LLM streaming failure, and database persistence failure roll back the transaction.

## Answer Flow

Question -> validate -> retrieve related chunks -> build structured prompt -> stream LLM answer -> emit citations -> persist message history.

Both non-streaming and streaming persistence paths are implemented.
