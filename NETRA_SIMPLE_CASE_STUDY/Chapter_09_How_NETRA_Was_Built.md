# Chapter 9: How NETRA Was Built (Development Lifecycle)

Understanding how NETRA evolved helps you see *why* the codebase looks the way it does today.

---

### Stage 1: Core Platform (v1)
- Built a FastAPI server (`api/main.py`) + `core/llm.py` (Gemini) + 7 specialist agents (`agents/*.py`) wired with LangGraph (`core/orchestrator.py`).
- Added safe tools (`core/tools.py`), SQLite persistence (`core/db.py`), RBAC (`core/rbac.py`), and approval gates (`core/policies.py`).

### Stage 2: Router v1 & Telemetry
- Built `core/neural_router.py` (TF-IDF + MLP) to reduce LLM routing calls, plus `core/telemetry.py` and `logs/runs.jsonl` to record real run latencies and tokens.

### Stage 3: Dataset & NIC 2.0 ML Pipeline
- `nic/feedback/dataset_builder.py` combined seed prompts, human-labeled expansions, and real `runs.jsonl` logs (`211` raw → `187` unique rows → `112 train / 28 val / 47 test`).
- Built and evaluated `SemanticEncoder` (MiniLM + 11 features), `LightGBM` baseline, `MultiTaskNICNet` (PyTorch), `PredictivePerformanceNetwork` (GBR), `TemperatureScaler` + `OODDetector`, and `ConstrainedLinUCB`.
- Wrapped everything into `NICServingAdapter` (`nic/serving/adapter.py`) and plugged it into `core/orchestrator.py` and `core/search_engine.py` in **Shadow Mode**.

### Stage 4: NETRA 2.0 (CIE, NMO, Hybrid RAG)
- Added `cie/` (3-layer memory, deduplication, compression, token budgets), `nmo/` (hierarchical planner + bounded autonomous loop), `core/execution_engine.py` (parallel DAG execution), `core/model_gateway.py` (OpenRouter + Gemini), and `rag/` (BM25 + Vector RRF) on `/v2/*` and `/rag/*` routes.

### Stage 5: Immersive Frontend & MITHI
- Built the React 19 + Three.js 3D Neural Eye (`components/Eye/`) and the free-roaming 2D pixel-art companion **MITHI** (`components/Mithi/`) connected through `EventBridge.ts`.

### Stage 6: Testing & Validation
- Verified via `evals/test_security.py` (22/22), `evals/test_netra2.py` (16/16), `evals/test_cie.py`, `evals/test_autonomous.py`, `nic/tests/*`, and Phase 1 Shadow Validation (`reports/nic2_phase1_shadow_validation.md`).
