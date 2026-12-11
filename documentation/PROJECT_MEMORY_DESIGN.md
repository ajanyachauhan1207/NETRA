# Module 4: Project Intelligence & Persistent Memory Design

## Memory & State Layers
1. **Session Memory**: Active task context & short-lived handoffs (`cie/memory_layers.py`).
2. **Project Memory**: Long-lived project architecture, Architectural Decision Records (`ADR`), constraints, and versioned artifact references (`core/artifacts.py` + `core/memory.py`).
3. **Execution Memory & Checkpoints**: Per-execution DAG node states, completed outputs, and iteration history persisted to SQLite/PostgreSQL (`execution_checkpoints` table in `core/db.py`).

## Storage Mapping
- **PostgreSQL / SQLite (`core/db.py`)**: Authoritative store for `jobs`, `execution_checkpoints`, `project_snapshots`, `adrs`, `approvals`, `audit_log`.
- **Redis-Compatible Ephemeral Cache (`cie/cache.py`)**: Fast coordination, idempotency, and context caching.
- **Qdrant (`NETRA_QDRANT_URL` in `core/memory.py`)**: Semantic retrieval over project docs and past findings.

## Crash & Interrupt Recovery
- On resume (`resume_execution(execution_id)`), completed `PlanNode`s are loaded directly from `execution_checkpoints` and skipped, executing only `PENDING`/`FAILED`/`TIMED_OUT` downstream nodes.
