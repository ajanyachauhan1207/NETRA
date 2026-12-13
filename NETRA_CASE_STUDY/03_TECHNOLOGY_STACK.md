# 03 — Technology Stack Inventory

> **Rule**: Only technologies actually present in `requirements.txt`, `requirements-prod.txt`, `apps/frontend/package.json`, or imported in repository source files are listed as implemented.

## 1. Backend & AI/ML Stack

| Technology | Version / Source | Problem Solved | Where Used in NETRA | Alternatives |
|---|---|---|---|---|
| **Python** | `3.13` (`.venv`) | Primary backend & ML runtime | All `api/`, `core/`, `nic/`, `cie/`, `rag/`, `nmo/`, `agents/` | Go / Node.js |
| **FastAPI** | `0.165.0` ([requirements.txt](file:///d:/netra/requirements.txt)) | Async/sync REST API, OpenAPI docs, `StreamingResponse` SSE, DI (`Depends`) | [api/main.py](file:///d:/netra/api/main.py) | Flask, Litestar, Django Ninja |
| **Uvicorn** | `0.55.0` | ASGI HTTP server | [launch_netra.ps1](file:///d:/netra/launch_netra.ps1), [Dockerfile](file:///d:/netra/Dockerfile) | Hypercorn, Gunicorn |
| **Pydantic** | `2.14.4` | Typed request/response schemas & runtime validation | `core/models.py`, `nic/decision/schemas.py`, `cie/schemas.py`, `nmo/schemas.py`, `rag/schemas.py` | `dataclasses`, `attrs`, Marshmallow |
| **LangGraph** | `1.2.24` | Stateful directed agent orchestration graph (`StateGraph`) | [core/orchestrator.py:150](file:///d:/netra/core/orchestrator.py#L150) | CrewAI, AutoGen, custom FSM |
| **google-genai** | Installed | Official Gemini SDK (`_client.models.generate_content`, `.aio`, `_stream`) | [core/llm.py:7](file:///d:/netra/core/llm.py#L7), [core/model_gateway.py:128](file:///d:/netra/core/model_gateway.py#L128) | Raw REST via `httpx`, LiteLLM |
| **httpx** | Installed | Async HTTP client for OpenRouter & web page fetching | [core/model_gateway.py:7](file:///d:/netra/core/model_gateway.py#L7), [core/tools.py](file:///d:/netra/core/tools.py) | `aiohttp`, `requests` |
| **PyTorch (`torch`)** | `.venv` | Neural network definition, Focal Loss, AdamW, LBFGS temperature scaling | [nic/models/multitask_net.py](file:///d:/netra/nic/models/multitask_net.py), [nic/confidence/calibration.py](file:///d:/netra/nic/confidence/calibration.py) | JAX, TensorFlow, ONNX Runtime |
| **SentenceTransformers** | Optional (`requirements-prod.txt`) | `all-MiniLM-L6-v2` 384-dim semantic text embeddings (with HashingVectorizer fallback) | [nic/encoders/semantic_encoder.py](file:///d:/netra/nic/encoders/semantic_encoder.py), [rag/embeddings.py](file:///d:/netra/rag/embeddings.py) | OpenAI embeddings, BGE, FastEmbed |
| **LightGBM & scikit-learn** | `.venv` | Gradient boosted tree baseline, GBR performance regression, TF-IDF, LogisticRegression, Platt scaling | `nic/models/lightgbm_baseline.py`, `nic/performance/predictor.py`, `core/neural_router.py` | XGBoost, CatBoost |
| **NumPy & Joblib** | `.venv` | Matrix math (LinUCB, cosine sim) & model serialization (`.joblib`) | `nic/**`, `core/neural_router.py` | `pickle` (unsafe), Safetensors |
| **ddgs** | Installed | Zero-key DuckDuckGo web search | [core/search_engine.py](file:///d:/netra/core/search_engine.py), [core/tools.py](file:///d:/netra/core/tools.py) | Tavily, Serper, Brave Search API |
| **SQLite / PostgreSQL (`psycopg`)** | Stdlib / Optional | Transactional persistence for jobs, approvals, templates, schedules, RAG chunks, project checkpoints | [core/db.py](file:///d:/netra/core/db.py), [core/migrations.py](file:///d:/netra/core/migrations.py) | DuckDB, MySQL, Redis |
| **Qdrant (`qdrant-client`)** | Optional (`requirements-prod.txt`) | Vector DB support when `NETRA_QDRANT_URL` is configured | [core/memory.py:50](file:///d:/netra/core/memory.py#L50) | pgvector, Chroma, FAISS |

---

## 2. Frontend Stack (`apps/frontend/package.json`)

| Technology | Version | Purpose | Where Used |
|---|---|---|---|
| **React & ReactDOM** | `^19.0.0` | Component UI & state management | `apps/frontend/src/App.tsx`, `components/HUD/*` |
| **TypeScript** | `~5.7.2` | Compile-time type safety across API & animation engines | `apps/frontend/src/**/*.ts(x)` |
| **Vite** | `^6.0.0` | Dev server & Rollup production bundler (`dist/`) | [apps/frontend/vite.config.ts](file:///d:/netra/apps/frontend/vite.config.ts) |
| **Three.js + R3F + Drei** | `^0.187.0` / `^9.8.2` / `^10.7.9` | 3D Neural Eye, custom GLSL iris/pupil/starfield/nebula shaders | `components/Eye/*`, `shaders/*` |
| **Framer Motion & GSAP** | `^12.0.0` / `^3.15.1` | Startup timeline (`gsap`) & HUD panel transitions (`framer-motion`) | `App.tsx`, `HUD/*` |
| **Tailwind CSS & Lucide** | `^4.3.5` / `^0.468.0` | Utility styling & crisp UI iconography | `styles.css`, `components/*` |
| **HTML5 2D Canvas** | Browser Native | Full-viewport pixel-art MITHI sprite overlay (`imageSmoothingEnabled = false`) | [MithiSprite.tsx](file:///d:/netra/apps/frontend/src/components/Mithi/MithiSprite.tsx) |
| **Web Audio API** | Browser Native | Procedural ambient HUD audio + MITHI bird chirps | [AudioManager.ts](file:///d:/netra/apps/frontend/src/audio/AudioManager.ts), [SoundController.ts](file:///d:/netra/apps/frontend/src/engine/mithi/SoundController.ts) |
