# NETRA NIC 2.0 — Complete Technical Case Study & Deep Learning Documentation

> **Audit Basis**: Strictly verified against actual source code, datasets, evaluation JSONs, and model artifacts in `d:\netra`. No original source files were modified.  
> **Deployment Truth**: `NICConfig.deployment_mode` is currently **`"shadow"`** ([nic/config/settings.py](file:///d:/netra/nic/config/settings.py)). NIC 2.0 logs predictions and agreements without overriding production routing.

---

## Documentation Map

| File | Scope | Key Modules Covered |
|---|---|---|
| [01_PROJECT_OVERVIEW.md](file:///d:/netra/NETRA_CASE_STUDY/01_PROJECT_OVERVIEW.md) | Executive summary, problem statement, repo inventory, implemented vs. partial vs. planned status | Whole repository |
| [02_SYSTEM_ARCHITECTURE.md](file:///d:/netra/NETRA_CASE_STUDY/02_SYSTEM_ARCHITECTURE.md) | End-to-end architecture, Mermaid diagrams, request lifecycle (v1, search, v2 DAG, shadow NIC) | `api/main.py`, `core/orchestrator.py`, `nmo/`, `nic/serving/adapter.py` |
| [03_TECHNOLOGY_STACK.md](file:///d:/netra/NETRA_CASE_STUDY/03_TECHNOLOGY_STACK.md) | Verified languages, frameworks, ML libraries, internals, alternatives, mastery focus | `requirements.txt`, `requirements-prod.txt`, `apps/frontend/package.json` |
| [04_MACHINE_LEARNING_MODELS.md](file:///d:/netra/NETRA_CASE_STUDY/04_MACHINE_LEARNING_MODELS.md) | Deep-dive chapters on all 8 ML/AI models & decision engines in NETRA | `core/neural_router.py`, `nic/**` |
| [05_DATASET_AND_TRAINING.md](file:///d:/netra/NETRA_CASE_STUDY/05_DATASET_AND_TRAINING.md) | Data collection, leakage-free splitting, feature engineering, actual benchmark metrics | `nic/feedback/dataset_builder.py`, `datasets/evaluation/*.json` |
| [06_BACKEND_DEEP_DIVE.md](file:///d:/netra/NETRA_CASE_STUDY/06_BACKEND_DEEP_DIVE.md) | Code walkthroughs of FastAPI, LLM/Gateway, Orchestrator, DAG, CIE, RAG, RBAC, DB | `api/main.py`, `core/*`, `cie/*`, `rag/*`, `nmo/*` |
| [07_FRONTEND_AND_APIS.md](file:///d:/netra/NETRA_CASE_STUDY/07_FRONTEND_AND_APIS.md) | React 19 + Three.js 3D Eye + 2D MITHI sprite engine, SSE client, API surface | `apps/frontend/src/**`, `api/main.py` |
| [08_ALGORITHMS_AND_MATHEMATICS.md](file:///d:/netra/NETRA_CASE_STUDY/08_ALGORITHMS_AND_MATHEMATICS.md) | From-scratch math & equations: Focal Loss, Temperature Scaling, Cosine OOD, LinUCB, RRF, DAGs | `nic/**`, `cie/**`, `rag/**`, `nmo/**` |
| [09_ENGINEERING_DECISIONS.md](file:///d:/netra/NETRA_CASE_STUDY/09_ENGINEERING_DECISIONS.md) | Architectural trade-offs, multi-model rationale, uncertainty handling, technical debt | Cross-cutting |
| [10_DEPLOYMENT_AND_SAFETY.md](file:///d:/netra/NETRA_CASE_STUDY/10_DEPLOYMENT_AND_SAFETY.md) | Shadow/Assisted/Active modes, RBAC, sandboxing, startup warmup, shadow validation results | `nic/config/settings.py`, `core/rbac.py`, `core/tools.py`, `reports/` |
| [11_LEARNING_ROADMAP.md](file:///d:/netra/NETRA_CASE_STUDY/11_LEARNING_ROADMAP.md) | 8-level mastery curriculum from Python/math to building NETRA independently | All files mapped to study levels |
| [12_INTERVIEW_PREPARATION.md](file:///d:/netra/NETRA_CASE_STUDY/12_INTERVIEW_PREPARATION.md) | Beginner → Senior ML Architect & mathematical defense Q&A grounded in NETRA | End-to-end |
| [13_GLOSSARY.md](file:///d:/netra/NETRA_CASE_STUDY/13_GLOSSARY.md) | Precise definitions of every ML, systems, and NETRA-specific term | End-to-end |
