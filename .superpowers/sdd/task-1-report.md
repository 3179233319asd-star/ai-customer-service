# Task 1 Report: Vector Store Deletion Boundary

## Scope
- Added `delete_vectors(self, *, vector_ids: list[str]) -> None` to the vector store protocol.
- Implemented vector deletion in `InMemoryVectorStore`.
- Implemented vector deletion in `ChromaVectorStore`.
- Added a focused in-memory deletion test in `backend/tests/test_knowledge_base_module.py`.

## Verification
- Failing state confirmed with:
  - `pytest backend/tests/test_knowledge_base_module.py::test_in_memory_vector_store_deletes_requested_vectors -q`
- Passing state confirmed with:
  - `pytest backend/tests/test_knowledge_base_module.py::test_in_memory_vector_store_deletes_requested_vectors -q`

## Notes
- No document deletion API, service, or repository code was added in this task.
- The new vector deletion behavior treats missing vector ids as already deleted.

## Review Fix
- Fix implemented: added focused coverage for `ChromaVectorStore.delete_vectors` in `backend/tests/test_knowledge_base_module.py` using a fake `chromadb` module injected through `sys.modules`, and asserted the fake collection receives the exact ids passed to `delete_vectors`.
- Tests run and results:
  - `pytest backend/tests/test_knowledge_base_module.py::test_in_memory_vector_store_deletes_requested_vectors -q` - passed
  - `pytest backend/tests/test_knowledge_base_module.py::test_chroma_vector_store_delete_vectors_passes_requested_ids -q` - passed
- Files changed:
  - `backend/tests/test_knowledge_base_module.py`
  - `.superpowers/sdd/task-1-report.md`
