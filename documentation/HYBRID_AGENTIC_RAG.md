# NETRA — Hybrid Agentic RAG & Knowledge Intelligence Architecture

## 1. Architecture Diagram
```text
Document Sources (PDF / DOCX / XLSX / CSV / JSON / HTML / Code / MD / TXT)
  -> rag/ingestion.py (Validation, 10MB Cap, Secret Scrubbing, Parsing)
  -> rag/chunking.py (Structure-Aware Heading/Code/Paragraph + Parent-Child Chunking)
  -> rag/embeddings.py (Cached all-MiniLM-L6-v2 Batch Embeddings + SHA-256 Cache)
  -> rag/vector_store.py (Persistent SQLite/PostgreSQL + Optional Qdrant Mirror)
  -> rag/retriever.py (Dense Vector + Okapi BM25 -> RRF Fusion -> Reranker -> Query Cache)
  -> rag/agentic_rag.py (Decision Router -> 4-Layer Knowledge -> Injection Sanitizer -> CIE Compression -> Citations)
  -> core/orchestrator.py & api/main.py (/rag/*) & MemoryPanel.tsx
```

## 2. Four-Layer Knowledge Architecture
1. `conversation_memory` — Selective session/user preferences and summaries.
2. `knowledge_rag` — Uploaded PDFs, papers, documentation, datasets.
3. `project_rag` — Incremental repository/codebase indexer respecting `.gitignore` and excluding `.venv`, `node_modules`, `dist`, and secrets.
4. `knowledge_graph` — Document-to-entity linking via `core/knowledge_graph.py`.

## 3. Modules & Files
- `rag/schemas.py`, `rag/embeddings.py`, `rag/chunking.py`, `rag/ingestion.py`, `rag/vector_store.py`, `rag/retriever.py`, `rag/agentic_rag.py`, `rag/__init__.py`
- Integrations: `core/orchestrator.py`, `api/main.py`, `apps/frontend/src/lib/netra.ts`, `apps/frontend/src/components/MemoryPanel.tsx`
- Evaluation: `evals/test_rag.py`
