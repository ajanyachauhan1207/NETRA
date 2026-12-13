# Chapter 3: All Technologies and Software Used

Here is every real technology found inside `d:\netra` (from `requirements.txt`, `requirements-prod.txt`, `apps/frontend/package.json`, and Python/TS imports), explained in simple terms.

---

## 1. Backend & AI Technologies

| Technology | What is it? (Simple) | Why does NETRA need it? | Where is it in my code? |
|---|---|---|---|
| **Python 3.13** | Programming language | Easy to write AI/ML, data science, and web APIs | All `.py` files (`api/`, `core/`, `nic/`, `rag/`) |
| **FastAPI** | Web framework for building APIs | Creates endpoints like `/search/stream`, `/task`, `/nic/status` quickly with automatic validation | [api/main.py](file:///d:/netra/api/main.py) |
| **Uvicorn** | Web server runner | Actually runs FastAPI and listens for browser requests on port `8000` | [launch_netra.ps1](file:///d:/netra/launch_netra.ps1) |
| **Pydantic** | Data shape checker | Makes sure inputs/outputs (like `TaskRequest` or `NICRecommendation`) have the right fields and types | `core/models.py`, `nic/decision/schemas.py` |
| **LangGraph** | Workflow graph library | Connects `START -> choose_agent -> specialist -> END` cleanly as a state machine | [core/orchestrator.py](file:///d:/netra/core/orchestrator.py#L150) |
| **google-genai** | Official Google Gemini SDK | Sends prompts to Gemini models (`gemini-3.5-flash`, `lite`, `pro`) and streams answers back | [core/llm.py](file:///d:/netra/core/llm.py#L13) |
| **httpx** | Modern HTTP client | Lets NETRA call external APIs (like OpenRouter) asynchronously without blocking | [core/model_gateway.py](file:///d:/netra/core/model_gateway.py#L106) |
| **PyTorch (`torch`)** | Deep Learning library | Builds and trains `MultiTaskNICNet` (the neural network inside NIC 2.0) | [nic/models/multitask_net.py](file:///d:/netra/nic/models/multitask_net.py) |
| **SentenceTransformers** | Text-to-numbers AI library | Runs `all-MiniLM-L6-v2` to turn sentences into 384-number meaning lists (embeddings) | [nic/encoders/semantic_encoder.py](file:///d:/netra/nic/encoders/semantic_encoder.py) |
| **scikit-learn & LightGBM** | Classical ML libraries | Trains TF-IDF routers, decision trees (`LightGBM`), `GBR` latency predictors, and calibration | `core/neural_router.py`, `nic/models/lightgbm_baseline.py` |
| **NumPy & Joblib** | Math & model saving tools | Fast matrix math (for LinUCB/cosine similarity) and saving trained models to `.joblib` files | `nic/**`, `model_artifacts/` |
| **ddgs** | DuckDuckGo search library | Searches the live web for free without needing a search API key | [core/search_engine.py](file:///d:/netra/core/search_engine.py) |
| **SQLite / PostgreSQL** | Databases | Saves jobs, approvals, templates, schedules, and RAG document chunks permanently | [core/db.py](file:///d:/netra/core/db.py) |
| **Qdrant** *(optional)* | Vector database | Optional external vector store when `NETRA_QDRANT_URL` is configured | [core/memory.py](file:///d:/netra/core/memory.py#L50) |

---

## 2. Frontend Technologies (`apps/frontend/`)

| Technology | What is it? (Simple) | Why does NETRA need it? | Where is it in my code? |
|---|---|---|---|
| **React 19** | UI library | Builds interactive panels, buttons, command bar, and settings modal | [apps/frontend/src/App.tsx](file:///d:/netra/apps/frontend/src/App.tsx) |
| **TypeScript** | JavaScript with types | Catches typos and data mismatches before the code even runs in the browser | `apps/frontend/src/**/*.ts(x)` |
| **Vite** | Fast build & dev tool | Runs the local dev server and bundles React/TS into `dist/` for production | [apps/frontend/vite.config.ts](file:///d:/netra/apps/frontend/vite.config.ts) |
| **Three.js + React Three Fiber** | 3D graphics engine | Renders NETRA's animated 3D Neural Eye, iris fibers, and starfield using GPU shaders | `apps/frontend/src/components/Eye/` |
| **Framer Motion & GSAP** | Animation libraries | Smooth startup animations and panel transitions | `App.tsx`, `HUD/` |
| **HTML5 2D Canvas** | 2D drawing surface | Draws MITHI (the free-roaming 2D pixel-art baby parrot) crisply across the screen | [MithiSprite.tsx](file:///d:/netra/apps/frontend/src/components/Mithi/MithiSprite.tsx) |
| **Web Audio API** | Browser sound synthesizer | Generates gentle UI tones and MITHI's chirps with zero external MP3 files | `audio/AudioManager.ts`, `engine/mithi/SoundController.ts` |

### What should I remember?
- Every backend tool has a clear job: **FastAPI** talks to the browser, **PyTorch/sklearn/LightGBM** power local ML decisions, and **google-genai** talks to Gemini.
- NETRA uses **SQLite** out of the box (a single file `memory/netra.db`) and can switch to **PostgreSQL** if you set `NETRA_DATABASE_URL`.
