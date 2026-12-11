# NETRA 2.0 — Architecture Overview

## Design Philosophy
NETRA 2.0 is a modular monolith engineered for **maximum output quality, minimum latency, minimum unnecessary API calls, and fault-tolerant parallel execution**.

## Logical Modules
1. **API Gateway** (`api/main.py`): FastAPI entrypoint, RBAC (`viewer < runner < admin`), rate limiting, security headers, v1 + `/v2/*` routes.
2. **NIC — Neural Intelligence Classifier** (`nic/`): Hybrid deterministic + `MultiTaskNICNet` classifier outputting validated `NICClassification` (`DIRECT | PARALLEL | SEQUENTIAL | HYBRID`) with zero LLM calls by default.
3. **NMO — Neural Model Orchestrator** (`nmo/`): Central decision engine (Model Router, Task Planner, Dependency Resolver, Adaptive Scheduler, Context Allocator, Budget Controller, Health Monitor, Execution Coordinator).
4. **Model Gateway & Registry** (`core/model_gateway.py`, `core/model_registry.py`): Provider-independent async/sync gateway with OpenRouter (`OPENROUTER_API_KEY`) as primary provider and Gemini fallback, centralized model metadata, token/latency tracking.
5. **Execution Engine** (`core/execution_engine.py`): `asyncio` DAG runner with bounded concurrency (`Semaphore`), idempotency deduplication, cancellation propagation, and `PENDING -> RUNNING -> COMPLETED/FAILED/TIMED_OUT/CANCELLED` state machine.
6. **Specialist Agent Runtime** (`agents/`, `core/agent.py`): 8 logical specialist capabilities (`research`, `code`, `data`, `ml`, `vision`, `eval_agent`, `deploy`, `security`) sharing `BaseAgent` async/sync runtime.
7. **Context Intelligence Engine** (`cie/`): 3-layer isolated memory (`global`, `agent`, `task`), `build_agent_context()`, `AgentHandoff`, credential scrubbing, compression, and versioned caching.
8. **Artifact Management System** (`core/artifacts.py`): Versioned artifact storage passing compact references instead of raw payloads.
9. **Reliability Engine** (`core/reliability.py`): Circuit breakers (`CLOSED/OPEN/HALF_OPEN`), exponential backoff with jitter, permanent-error short-circuiting, deadline-aware retries, and partial-result recovery.
10. **Synthesis & Streaming Engines** (`core/streaming.py`, `core/planner.py`): Incremental SSE delivery (`request_accepted`, `classification_completed`, `agent_started`, `agent_completed`, `content_delta`, `synthesis_started`, `final_completed`, `execution_failed`).
11. **Observability & Benchmarking** (`core/observability.py`, `evals/benchmark_netra2.py`): p50/p95/p99 latencies, TTFT, cost per request, cache hit rate, retry/failure rates.
