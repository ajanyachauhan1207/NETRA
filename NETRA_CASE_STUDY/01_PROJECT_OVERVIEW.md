# 01 — Project Overview & Complete Repository Inventory

## 1. Executive Summary
**NETRA** (Neural Engine for Task Routing & Autonomous Execution) is a modular multi-agent AI platform combining:
- A **FastAPI + LangGraph** v1 orchestration backend ([api/main.py](file:///d:/netra/api/main.py), [core/orchestrator.py](file:///d:/netra/core/orchestrator.py))
- **NIC 2.0 (Neural Intelligence Core)** — a multi-model local ML routing, latency/token prediction, calibration/OOD detection, and contextual-bandit stack (`nic/`) currently running in **`shadow` mode**
- **NETRA 2.0 (NMO + CIE + Async DAG Execution + Hybrid Agentic RAG)** — a dependency-aware orchestrator (`nmo/`, `cie/`, `rag/`, `core/execution_engine.py`) exposed on `/v2/*` and `/rag/*` routes
- A **React 19 + TypeScript + Three.js/WebGL** interface featuring a shader-driven 3D Neural Iris (`apps/frontend/src/components/Eye/`) and a free-roaming 2D pixel-art companion (**MITHI**, `apps/frontend/src/components/Mithi/`).

---

## 2. Problem Statement & Motivation
Routing every user prompt to the largest frontier LLM or running all specialist agents sequentially wastes latency, tokens, and API quota. NETRA solves three core engineering problems:
1. **Local Pre-LLM Decision Making (NIC 2.0)**: Predict *which* specialist agent (`research`, `code`, `data`, `ml`, `vision`, `deploy`, `security`), *which* model tier (`fast`, `balanced`, `pro`), and *which* search strategy (`none`, `targeted`, `deep`) are needed in `< 25 ms` locally before making expensive LLM API calls.
2. **Safe Uncertainty Handling**: Standard classifiers output overconfident softmax scores on gibberish or ambiguous prompts. NIC 2.0 pairs **Temperature Scaling** with **Cosine-Similarity + Entropy OOD Detection** so uncertain/OOD inputs fall back safely.
3. **Structured Context & Execution**: **CIE** (`cie/`) constructs minimal, deduplicated, token-budgeted context packages per agent instead of forwarding raw conversation dumps, while **NMO** (`nmo/`) schedules independent tasks concurrently via DAG stages.

---

## 3. Repository Inventory & Implementation Status

| Directory / File | Responsibility | Status |
|---|---|---|
| [api/main.py](file:///d:/netra/api/main.py) (1023L) | FastAPI entry point, middleware, static UI serving, v1, `/nic/*`, `/v2/*`, `/rag/*` routes | **Implemented** |
| [core/orchestrator.py](file:///d:/netra/core/orchestrator.py) (310L) | LangGraph `StateGraph` single-agent router (`run_task`, `choose_agent`) + NIC shadow/assisted/active hook | **Implemented** |
| [core/planner.py](file:///d:/netra/core/planner.py) (400L) | Multi-step planner (`make_plan`, `run_plan`) with parallel stage grouping | **Implemented** |
| [core/llm.py](file:///d:/netra/core/llm.py) (190L) | `google-genai` sync/async/streaming client (`gemini-3.5-flash`, `gemini-3.5-flash-lite`, `gemini-3.5-pro`) | **Implemented** |
| [core/model_gateway.py](file:///d:/netra/core/model_gateway.py) (270L) | Provider-independent async gateway (OpenRouter primary + Gemini fallback) | **Implemented** (OpenRouter key optional; `.env` has `GEMINI_API_KEY` only) |
| [core/execution_engine.py](file:///d:/netra/core/execution_engine.py) (234L) | Async DAG executor, critical-path calculation, semaphore concurrency, idempotency cache | **Implemented** |
| [core/neural_router.py](file:///d:/netra/core/neural_router.py) (811L) | Router v1 (TF-IDF + MLP, versioned `router_brain.joblib`, rollback, keyword heuristics) | **Implemented** |
| [core/db.py](file:///d:/netra/core/db.py) (83L) & [core/migrations.py](file:///d:/netra/core/migrations.py) (104L) | Dual SQLite (WAL) / PostgreSQL (`psycopg`) relational store & versioned schema migrations | **Implemented** (SQLite active by default) |
| [core/rbac.py](file:///d:/netra/core/rbac.py) (150L) & [core/policies.py](file:///d:/netra/core/policies.py) (164L) | `viewer`/`runner`/`admin` RBAC + audit log + tool approval gates | **Implemented** |
| [agents/*.py](file:///d:/netra/agents/research.py) (8 files) | `ResearchAgent`, `CodeAgent`, `DataAgent`, `MLAgent`, `VisionAgent`, `DeployAgent`, `SecurityAgent`, `EvaluationAgent` | **Implemented** (`eval_agent.py` has duplicate definitions at L27–225 & L258–446) |
| `nic/**/*.py` | Semantic encoder, LightGBM baseline, `MultiTaskNICNet`, Perf predictor, Calibration/OOD, LinUCB, Shadow adapter | **Implemented in `shadow` mode** (`nic/config/settings.py`) |
| `nmo/*.py` | `NMOEngine`, `HierarchicalTaskPlanner`, `AutonomousExecutor` | **Implemented (Backend `/v2/*` & evals; not wired to React UI)** |
| `cie/*.py` | 3-layer memory store, classifier, scorer, dedup, compressor, budgeter, cache | **Implemented** |
| `rag/*.py` | Multi-format parser, semantic/code chunking, MiniLM/hash embeddings, BM25+Vector RRF hybrid search | **Implemented (Backend `/rag/*` & evals; not wired to React UI)** |
| `apps/frontend/src/**` | React 19 HUD, 3D WebGL Eye, Spatial Audio, 2D Pixel-Art MITHI overlay | **Implemented** (consumes v1 `/search/stream`, `/jobs/*`, `/nic/*`) |
| `evals/*.py` & `nic/tests/*.py` | Unit, integration, security, RAG, CIE, autonomous, and shadow validation tests | **Implemented** |

### Explicitly Unimplemented / Inactive Features
- **WebSockets**: Zero `@app.websocket` routes exist; streaming uses HTTP SSE (`StreamingResponse`).
- **Active Autonomous NIC Routing**: `deployment_mode = "shadow"` (`nic/config/settings.py`); `assisted` and `active` modes are coded in `core/orchestrator.py:203-211` but gated pending `>= 50` genuine shadow outcomes ([reports/nic2_phase1_shadow_validation.md](file:///d:/netra/reports/nic2_phase1_shadow_validation.md)).
- **MITHI Conversational Gemini Endpoint**: MITHI's animation/event bridge is implemented client-side; no `/mithi/chat` backend route exists yet.
