# AI Architecture Design

## Pipeline

Document -> Parser -> Chunker -> Embedding -> Vector DB -> Retriever -> Prompt Builder -> LLM -> Citation -> SSE Streaming.

Core RAG logic will be implemented manually instead of hidden inside LangChain.

## Implemented Ingestion Boundaries

- `DocumentParser`: extracts text from txt, md, and pdf files. PDF extraction uses `pypdf` only as a low-level parser utility.
- `TextChunker`: creates deterministic overlapping chunks and preserves markdown heading metadata for citations.
- `EmbeddingClient`: generates batch embeddings through an OpenAI-compatible provider or deterministic local provider for tests.
- `VectorStore`: writes embedded chunks to Chroma or an in-memory test adapter while returning stable vector ids.
- `KnowledgeService`: validates uploads, detects duplicate content hashes per user, stores files, persists `knowledge_documents`, persists `knowledge_chunks`, generates embeddings, writes vectors, and records parser/indexing failures.
- `KnowledgeRetriever`: embeds questions, searches vector candidates, applies top-k and similarity thresholds, enforces user isolation with database lookup, and returns citation-ready retrieval items with a snapshot.
- `PromptBuilder`: keeps system prompt, business prompt, retrieved context, conversation history, and user input separate, adds anti-hallucination and contradiction rules, renders an auditable final template, and trims context and history to configured budgets.
- `LLMClient`: normalizes non-streaming completion responses and streaming chunks from an OpenAI-compatible provider. A deterministic offline client is available for tests and local verification.
- `RagAnswerService`: loads owned session history, runs retrieval, builds prompts, calls the LLM client, and returns answer text or stream events plus citations and retrieval snapshot.
- `ChatService`: enforces daily question limits, persists full chat turns by saving the user question, generating the RAG answer, saving the assistant message with citations and retrieval snapshot, increments usage counters, and commits atomically. The streaming path aggregates emitted deltas before final persistence.

## Streaming Events

SSE chat uses the same retrieval and prompt-building pipeline as non-streaming chat:

- `metadata`: model, citations, retrieval snapshot, retry hint, and user message UUID.
- `delta`: assistant content fragment.
- `heartbeat`: protocol keepalive for long-running responses.
- `done`: assistant message UUID, final model, token usage, finish reason, citations, and retrieval snapshot after commit.
- `error`: safe API-level failure notice.

The service layer treats timeout, cancellation, disconnect, provider failure, vector-store failure, and database failure as rollback conditions. Successful chat turns increment daily usage counters; generation failures increment `llm_error_count` after message rollback.
