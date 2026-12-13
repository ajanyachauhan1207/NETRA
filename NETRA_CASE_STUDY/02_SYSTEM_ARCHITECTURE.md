# 02 — System Architecture & Request Lifecycle

## 1. High-Level System Architecture

```mermaid
flowchart TB
  subgraph FE["Frontend (apps/frontend/src)"]
    UI["React 19 HUD (App.tsx, CommandBar, ActivityPanel)"]
    EYE["3D WebGL Neural Eye (EyeScene.tsx + GLSL Shaders)"]
    MITHI["2D Pixel-Art MITHI Overlay (MithiSprite.tsx)"]
    EB["netraEventBridge (EventBridge.ts)"]
    UI --> EB
    EB --> EYE
    EB --> MITHI
  end

  subgraph API["FastAPI Layer (api/main.py)"]
    MW["Middleware: Trace ID, Rate Limit, Security Headers, CORS"]
    RBAC["RBAC Guard (core/rbac.py)"]
    R_V1["v1 Routes: /search/stream, /task, /plan, /jobs"]
    R_NIC["NIC Routes: /nic/status, /nic/recommend, /nic/shadow, /nic/mode"]
    R_V2["v2 Routes: /v2/orchestrate, /v2/autonomous, /rag/*"]
    MW --> RBAC --> R_V1 & R_NIC & R_V2
  end

  subgraph CORE["Orchestration & AI/ML"]
    ORCH["v1 LangGraph Orchestrator (core/orchestrator.py)"]
    NIC["NIC 2.0 Serving Adapter (nic/serving/adapter.py)"]
    NMO["NMOEngine + DAG ExecutionEngine (nmo/, core/execution_engine.py)"]
    CIE["CIE Context Engine (cie/router.py)"]
    RAG["Hybrid Agentic RAG (rag/retriever.py)"]
    LLM["core/llm.py (Gemini) & core/model_gateway.py (OpenRouter/Gemini)"]
  end

  UI -->|"fetch / SSE"| MW
  R_V1 --> ORCH
  ORCH -->|"shadow/assisted hook"| NIC
  ORCH --> LLM
  R_NIC --> NIC
  R_V2 --> NMO --> CIE & LLM
  NMO --> RAG
```

---

## 2. Verified Request Lifecycles (Source-Verified)

### Path A: Default UI Search Request (`CommandBar` → `/search/stream`)
1. **Frontend ([apps/frontend/src/App.tsx](file:///d:/netra/apps/frontend/src/App.tsx), [netra.ts:463](file:///d:/netra/apps/frontend/src/lib/netra.ts#L463))**: User submits prompt in `search` mode. `netraEventBridge.emit({ type: 'AI_LISTENING' })` updates the 3D Eye & triggers MITHI to fly toward the search bar. `streamSearch()` opens a `fetch` POST to `/search/stream`.
2. **Middleware ([api/main.py:95](file:///d:/netra/api/main.py#L95))**: Assigns `X-Trace-ID`, checks optional `_RATE_BUCKETS` (`NETRA_RATE_LIMIT_PER_MIN`), enforces `_require_viewer` RBAC ([core/rbac.py:53](file:///d:/netra/core/rbac.py#L53)).
3. **NIC Shadow Evaluation ([core/search_engine.py:276](file:///d:/netra/core/search_engine.py#L276))**: `stream_search()` calls `_resolve_search_with_nic()`, which invokes `nic_recommend()` once (`logs/nic_shadow.jsonl`). In `"shadow"` mode, NIC does **not** alter `effective_mode`.
4. **Retrieval + LLM Streaming ([core/search_engine.py:185, 378](file:///d:/netra/core/search_engine.py#L185))**: `_gather_sources()` runs DuckDuckGo (`ddgs`) + Wikipedia fallback, deduplicates/ranks URLs, builds a grounded prompt, and streams Gemini tokens via `generate_stream()` (`core/llm.py:110`) as SSE `data: ...` frames.
5. **Outcome Logging**: `record_outcome()` ([core/router_outcomes.py:15](file:///d:/netra/core/router_outcomes.py#L15)) writes actual latency, search strategy, and token counts to `logs/routing_outcomes.jsonl`.

### Path B: Task / Multi-Step Plan (`CommandBar` → `POST /jobs` → `GET /jobs/{id}/stream`)
1. `netra.ts` submits `POST /jobs` ([api/main.py:613](file:///d:/netra/api/main.py#L613)), persisted to SQLite/Postgres (`core/jobs.py:_save@73`) and queued onto a `ThreadPoolExecutor(max_workers=2)`.
2. `_execute@110` runs `run_task()` ([core/orchestrator.py:185](file:///d:/netra/core/orchestrator.py#L185)) or `run_plan()` ([core/planner.py:272](file:///d:/netra/core/planner.py#L272)).
3. In `run_task()`:
   - Calls `nic_recommend(task)` ([core/orchestrator.py:201](file:///d:/netra/core/orchestrator.py#L201)).
   - Checks `match_plugin_keyword(task)`; if no plugin matches, invokes compiled LangGraph `orchestrator` (`START -> choose_agent -> specialist_node -> END`).
   - `choose_agent@112` checks high-confidence `neural_router` (`>= 0.70` default) → medium tie-break with `_keyword_route` → low-confidence `ask(_ROUTER_PROMPT, tier="fast")` → keyword fallback.
   - Selected `BaseAgent.run()` executes tools (`core/tools.py`) and calls Gemini via `core/llm.py`.

### Path C: NETRA 2.0 Async DAG (`/v2/orchestrate` & `/v2/orchestrate/stream`)
1. `NMOEngine.build_plan()` ([nmo/nmo_engine.py:70](file:///d:/netra/nmo/nmo_engine.py#L70)) classifies request via `nic/classifier.py`, selects primary/fallback models from `ModelRegistry`, builds `PlanNode`s (`DIRECT`, `PARALLEL`, `SEQUENTIAL`, `HYBRID`), and topologically sorts stages (`resolve_stages@55`).
2. `ExecutionEngine.execute_plan()` ([core/execution_engine.py:71](file:///d:/netra/core/execution_engine.py#L71)) runs each stage concurrently under `asyncio.Semaphore`, builds minimal context via `cie/router.py:build_agent_context()`, calls `ModelGateway.agenerate()`, and saves partial checkpoints on failure.

---

## 3. NIC 2.0 Internal Serving Pipeline (`nic/serving/adapter.py`)

```mermaid
flowchart LR
  IN["NICRequest(query, explicit_tier)"] --> ENC["SemanticEncoder.encode_fused() -> 395-dim"]
  ENC --> MT["MultiTaskNICNet.forward() -> 10 heads"]
  MT --> CAL["TemperatureScaler (T >= 1.0) + Entropy"]
  ENC --> OOD["OODDetector (max cosine sim vs train_embeddings)"]
  CAL & OOD --> CONF["Confidence Band (high/medium/low) & is_ood flag"]
  CONF --> PERF["PredictivePerformanceNetwork (GBR) + Telemetry Blend"]
  CONF --> BANDIT["ConstrainedLinUCB (6 arms, shadow unless active)"]
  PERF & BANDIT --> REC["NICRecommendation + log to logs/nic_shadow.jsonl"]
```
