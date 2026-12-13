# Chapter 7: Understanding the Important Code Files

Here is a plain-English tour of the most important files in NETRA, what they do, and how they connect.

---

## 1. [api/main.py](file:///d:/netra/api/main.py) — The Front Door
- **Purpose:** Starts FastAPI, serves the React frontend, checks security/rate limits, and exposes every HTTP endpoint.
- **Key Functions:**
  - `_preload_nic_background()` (line 63): Loads MiniLM + PyTorch models in a background thread when the server boots so the first user doesn't wait 15+ seconds.
  - `trace_and_timing()` (line 95): Wraps every HTTP request with a trace ID, timing header, and security headers.
  - `search_engine_stream()` (line 334), `create_job()` (line 613), `orchestrate_v2()` (line 705), `nic_recommend_endpoint()` (line 249).
- **If it fails:** The entire backend API stops responding.

## 2. [core/orchestrator.py](file:///d:/netra/core/orchestrator.py) — The v1 Traffic Controller
- **Purpose:** Connects LangGraph (`StateGraph`) to your 7 specialist agents (`research`, `code`, `data`, `ml`, `vision`, `deploy`, `security`).
- **Key Functions:**
  - `choose_agent()` (line 112): Decides which agent runs (high-confidence ML → medium keyword tie-break → Gemini fast router → keyword fallback).
  - `run_task()` (line 185): Calls `nic_recommend()` for shadow logging, checks plugins, runs LangGraph, and records the final outcome via `record_outcome()`.
- **Depends on:** `agents/*`, `core/llm.py`, `core/neural_router.py`, `nic/serving/adapter.py`.

## 3. [nic/serving/adapter.py](file:///d:/netra/nic/serving/adapter.py) — NIC 2.0 Brain Wrapper
- **Purpose:** Loads all NIC 2.0 artifacts (`nic_multitask.pt`, `nic_calibration.joblib`, `perf_predictor.joblib`, `nic_linucb.joblib`) once (thread-safe `_ensure_loaded()`) and runs `recommend()` (line 118).
- **Key Flow:** Prompt → `SemanticEncoder` → `MultiTaskNICNet` → `TemperatureScaler` + `OODDetector` → `PredictivePerformanceNetwork` → `ConstrainedLinUCB` → `NICRecommendation` + `logs/nic_shadow.jsonl`.

## 4. [core/llm.py](file:///d:/netra/core/llm.py) & [core/model_gateway.py](file:///d:/netra/core/model_gateway.py) — AI Model Callers
- **`core/llm.py`:** Used by v1 agents & search. Calls Gemini (`gemini-3.5-flash`, `lite`, `pro`), retries only temporary errors (`429`, `503`, `timeout`), and records token usage.
- **`core/model_gateway.py`:** Used by NETRA 2.0 (`nmo/`). Supports OpenRouter + Gemini fallback with a `CircuitBreaker` (stops hammering a broken API for 20 seconds after 3 failures).

## 5. [nmo/nmo_engine.py](file:///d:/netra/nmo/nmo_engine.py) & [core/execution_engine.py](file:///d:/netra/core/execution_engine.py) — NETRA 2.0 Parallel Engine
- **`NMOEngine.build_plan()`:** Turns a request into a **DAG** (a checklist with dependencies) and groups independent steps into parallel stages (`resolve_stages()`).
- **`ExecutionEngine.execute_plan()`:** Runs each stage concurrently using `asyncio`, fetches trimmed context from `cie/router.py:build_agent_context()`, and saves partial results if one branch fails.

## 6. [apps/frontend/src/App.tsx](file:///d:/netra/apps/frontend/src/App.tsx) & [apps/frontend/src/lib/netra.ts](file:///d:/netra/apps/frontend/src/lib/netra.ts)
- **`App.tsx`:** Holds UI state (prompt, mode, tier, history) and emits events to `netraEventBridge` so the 3D Eye and MITHI react live.
- **`netra.ts`:** Contains all `fetch()` and SSE streaming functions (`streamSearch`, `streamJob`).
