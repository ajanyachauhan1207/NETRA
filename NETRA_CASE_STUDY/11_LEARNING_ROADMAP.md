# 11 — Personal Learning & Mastery Roadmap (Levels 1–8)

Use this 8-level curriculum to master every skill required to debug, evaluate, and independently rebuild NETRA NIC 2.0.

| Level | Focus | Core Concepts & NETRA Files to Study | Hands-On Exercise | Readiness Gate |
|---|---|---|---|---|
| **1. Python Foundations** | Asyncio, dataclasses, typing, pathlib, context managers | `core/config.py`, `core/db.py`, `core/tools.py` | Build a thread-safe SQLite context manager with WAL mode & path-traversal guard | Explain `contextmanager` rollback & `asyncio.Semaphore` |
| **2. Math & Statistics** | Dot products, L2 norm, softmax, cross-entropy, Wilson CI, MAE/RMSE | `nic/confidence/calibration.py`, `nic/evaluation/benchmark.py` | Compute cosine similarity & ECE on 10 predictions by hand/NumPy | Derive why L2-normalized dot product equals cosine similarity |
| **3. Classical ML** | TF-IDF, Logistic Regression, LightGBM, GBR, k-fold CV, macro-F1 | `core/neural_router.py`, `nic/models/lightgbm_baseline.py`, `nic/performance/predictor.py` | Train a 3-class text router with TF-IDF + LR and compute confusion matrix | Explain why macro-F1 beats accuracy on imbalanced tiers |
| **4. Deep Learning & NLP** | PyTorch `nn.Module`, LayerNorm, GELU, Focal Loss, MiniLM embeddings | `nic/encoders/semantic_encoder.py`, `nic/models/multitask_net.py` | Implement a 2-head PyTorch MLP (`agent` + `tier`) with `masked_smooth_l1` | Explain how `FocalLoss(gamma=1.5)` down-weights easy samples |
| **5. Backend & APIs** | FastAPI, Pydantic, Middleware, SSE streaming, RBAC, HMAC | `api/main.py`, `core/rbac.py`, `core/streaming.py` | Build a FastAPI SSE endpoint protected by `Depends(require_role("viewer"))` | Trace `trace_and_timing` middleware from request to response headers |
| **6. Advanced AI Architecture** | LangGraph `StateGraph`, DAG scheduling, CIE 3-layer memory, Hybrid RRF RAG | `core/orchestrator.py`, `nmo/nmo_engine.py`, `cie/router.py`, `rag/retriever.py` | Write a topological stage sorter (`resolve_stages`) for 4 dependent tasks | Explain why CIE compresses/dedups per-agent context instead of raw history |
| **7. Serving & MLOps** | Temperature scaling, OOD detection, LinUCB bandits, Shadow/Assisted/Active | `nic/serving/adapter.py`, `nic/bandits/contextual_bandit.py`, `core/model_gateway.py` | Implement `OODDetector` + `CircuitBreaker` and test with gibberish prompts | Explain why `T >= 1.0` guard and `shadow` mode protect production |
| **8. Full NETRA Mastery** | End-to-end debugging, live shadow validation, extending agents & UI | `reports/nic2_phase1_shadow_validation.md`, `apps/frontend/src/` | Add a new specialist tool in `ToolRegistry` & wire a `/v2/orchestrate` UI view | Defend all 12 architecture & math questions in `12_INTERVIEW_PREPARATION.md` |
