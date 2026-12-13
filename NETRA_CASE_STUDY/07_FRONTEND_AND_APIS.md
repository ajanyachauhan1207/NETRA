# 07 — Frontend & API Architecture

## 1. Frontend Architecture (`apps/frontend/src/`)
- **Main Shell ([App.tsx](file:///d:/netra/apps/frontend/src/App.tsx))**: Coordinates HUD state (`CommandMode`: `search | plan | task`, `ModelTier`: `fast | balanced | pro`, `ResponseDepth`), history persistence (`localStorage`), and `netraEventBridge` subscriptions.
- **Event Bus ([engine/EventBridge.ts](file:///d:/netra/apps/frontend/src/engine/EventBridge.ts))**: Decouples UI actions from 3D/2D visualizers using typed events (`AI_IDLE`, `AI_LISTENING`, `AI_PROCESSING`, `AI_ANALYZING`, `AI_EXECUTING`, `AI_SUCCESS`, `AI_ERROR`, `IMPULSE_SURGE`).
- **3D Neural Eye (`components/Eye/`, `shaders/`)**:
  - R3F `<Canvas>` (`EyeScene.tsx`) renders `Pupil`, `Iris`, `NeuralNetwork`, `Cornea`, `ImpulseSystem`, `OrbitalRings`, and `CosmicStarfield` driven by `sharedAnimationEngine` inside `useFrame` (zero React re-renders per frame).
- **2D Free-Roaming Companion MITHI (`components/Mithi/`)**:
  - Full-viewport transparent `<canvas>` overlay (`MithiSprite.tsx`, `imageSmoothingEnabled = false`) rendering a pre-decoded 63-frame `96×96` transparent pixel-art atlas (`public/assets/mithi/atlas.png`), decoupled interactive hitbox with pointer capture, dynamic DOM landmark scanning (`MithiLandingAnchors.ts`), cubic Bézier flight (`MithiFlight.ts`), and `MithiEventBridge.ts`.

## 2. Backend API Surface ([api/main.py](file:///d:/netra/api/main.py))

| Group | Endpoints | Role Gate | Streaming / Format |
|---|---|---|---|
| **Health & UI** | `GET /`, `GET /classic`, `GET /health` | Public | HTML / JSON |
| **v1 Execution** | `POST /task`, `POST /plan`, `POST /jobs`, `GET /jobs/{id}/stream`, `POST /output/refine` | `runner` / `viewer` | JSON & SSE (`text/event-stream`) |
| **Search** | `POST /search`, `POST /search/stream`, `GET /search` | `viewer` | JSON & SSE |
| **Router v1 & NIC 2.0** | `GET /router/status`, `POST /router/train`, `GET /nic/status`, `POST /nic/recommend`, `GET /nic/shadow`, `POST /nic/mode`, `GET /nic/benchmark` | `viewer` / `admin` | JSON |
| **NETRA 2.0 (`/v2/*`)** | `POST /v2/orchestrate`, `POST /v2/orchestrate/stream`, `POST /v2/autonomous`, `GET /v2/models`, `GET /v2/observability`, `GET /v2/tools`, `GET /v2/resources`, `POST /v2/jobs/{id}/pause\|resume` | `runner` / `viewer` | JSON & SSE |
| **RAG (`/rag/*`)** | `POST /rag/upload`, `GET /rag/documents`, `DELETE /rag/documents/{id}`, `POST /rag/search`, `POST /rag/index-project`, `GET /rag/metrics` | `runner` / `viewer` / `admin` | JSON |
| **Admin & Ops** | `GET /approvals`, `POST /approvals/{id}`, `GET /schedules`, `GET /templates`, `POST /webhooks/{name}`, `GET /admin/audit`, `POST /admin/migrate` | `viewer` / `admin` / HMAC | JSON |

> **Client Gap**: `apps/frontend/src/lib/netra.ts` currently wires `/search/stream`, `/jobs/*`, `/task`, `/plan`, `/nic/*`, `/memory/*`, and `/workspace/*`. The `/v2/*` and `/rag/*` routes are backend-complete and tested via `evals/` but not yet exposed in the React UI.
