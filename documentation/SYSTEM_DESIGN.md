# NETRA 2.0 — System Design

## Modular Monolith Boundaries
- **No unnecessary microservices**: All 14 logical subsystems communicate via typed Pydantic contracts in-process, avoiding network serialization overhead while maintaining clean package boundaries (`nic/`, `nmo/`, `cie/`, `core/`, `agents/`, `api/`).
- **Storage Stack**:
  - **SQLite (local dev) / PostgreSQL (production)**: Persistent task state, jobs, approvals, audit logs, memory chunks (`core/db.py`).
  - **In-process TTL/LRU Cache (Redis-compatible interface)**: Ephemeral context packages, idempotency keys, and circuit-breaker state (`cie/cache.py`, `core/reliability.py`).
  - **Qdrant (optional via `NETRA_QDRANT_URL`)**: Dense semantic retrieval for RAG (`core/memory.py`).
- **Concurrency Model**:
  - FastAPI `async` event loop drives `ExecutionEngine` (`asyncio.gather` + `asyncio.Semaphore`).
  - Synchronous legacy tools or CPU-bound steps run via `asyncio.to_thread` without blocking the event loop.
  - Agents cannot spawn other agents without NMO authorization (`ExecutionPlan`).
