# 06 — Backend Deep Dive (Code Walkthrough)

## 1. FastAPI Entry Point ([api/main.py](file:///d:/netra/api/main.py))
- **Background Warmup (`_preload_nic_background` @ L63)**: Spawns a daemon thread on startup to load `neural_router`, `SemanticEncoder`, and `NICServingAdapter` off the main event loop, avoiding cold-start blocking on the first HTTP request.
- **HTTP Middleware (`trace_and_timing` @ L95)**: Assigns `X-Trace-ID`, enforces sliding-window rate limits (`_RATE_BUCKETS`), measures `X-Process-Time-Ms`, and sets security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `CSP`).

## 2. LLM & Model Gateway
- **v1 Client ([core/llm.py](file:///d:/netra/core/llm.py))**: Wraps `google.genai.Client(http_options=HttpOptions(timeout=45_000))` for `gemini-3.5-flash`, `gemini-3.5-flash-lite`, and `gemini-3.5-pro`. Retries *only* transient markers (`429`, `500–504`, `timeout`, `unavailable`), records TTFT/token usage to `core/telemetry.py`.
- **v2 Gateway ([core/model_gateway.py](file:///d:/netra/core/model_gateway.py))**: Provider-independent async gateway (`OpenRouter` HTTP primary + `Gemini` fallback) with per-provider `CircuitBreaker` (`failure_threshold=3`, `recovery_timeout_s=20s`) and `AdaptiveResourceManager` AIMD concurrency control ([core/resource_manager.py](file:///d:/netra/core/resource_manager.py)).

## 3. Orchestration Engines (v1 vs. v2)
- **v1 LangGraph ([core/orchestrator.py:148-182](file:///d:/netra/core/orchestrator.py#L148-L182))**: Compiles a `StateGraph(TaskState)` with conditional routing (`choose_agent@112`) across 7 specialist nodes (`agents/*.py`). `run_task@185` invokes `nic_recommend()` for shadow telemetry (or assisted/active overrides when enabled).
- **v2 NMO & DAG ([nmo/nmo_engine.py](file:///d:/netra/nmo/nmo_engine.py), [core/execution_engine.py](file:///d:/netra/core/execution_engine.py))**:
  - `NMOEngine.build_plan@70` converts `NICClassification` into DAG `PlanNode`s (`DIRECT`, `PARALLEL`, `SEQUENTIAL`, `HYBRID`) and topologically sorts stages.
  - `ExecutionEngine.execute_plan@71` executes stages with bounded `asyncio.Semaphore`, idempotency cache, cancellation tokens, and partial-result checkpoint recovery.
  - `AutonomousExecutor` ([nmo/autonomous_loop.py](file:///d:/netra/nmo/autonomous_loop.py)) runs a bounded `Plan -> Execute -> Test -> Evaluate -> Correct` loop capped by `max_iterations`.

## 4. Context Intelligence Engine (`cie/`)
- **Central Function**: `build_agent_context()` ([cie/router.py:40](file:///d:/netra/cie/router.py#L40)) classifies task context, retrieves from 3 isolated memory layers (`Global`, `Agent`, `Task` in `cie/memory_layers.py` with `scrub_credentials`), scores relevance (`cie/scorer.py`), deduplicates shingles (`cie/dedup.py`), compresses text (`cie/compressor.py`), allocates token budgets (`cie/budget.py`), and validates completeness (`cie/validator.py`).

## 5. Hybrid Agentic RAG (`rag/`)
- **Pipeline**: `parse_document_bytes` (`rag/ingestion.py` — PDF, DOCX, XLSX, HTML, code, text) → structure-aware `chunk_document` (`rag/chunking.py`) → `PersistentRAGStore` SQLite (`rag/vector_store.py`) → `HybridRetriever` (`BM25Retriever` + `EmbeddingService` cosine similarity fused via RRF in `rag/retriever.py`) → `agentic_retrieve` (`rag/agentic_rag.py` with untrusted-text sanitization).

## 6. Relational Persistence & Migrations ([core/db.py](file:///d:/netra/core/db.py), [core/migrations.py](file:///d:/netra/core/migrations.py))
- `connect()` abstracts SQLite (`memory/netra.db`, WAL mode) and PostgreSQL (`psycopg` when `NETRA_DATABASE_URL` is set), adapting `?` placeholders to `%s`.
