# NETRA — Complete User Manual

**NETRA** (*Neural Engine for Thinking, Research & Autonomy* · नेत्र) is a modular multi-agent AI platform and search engine centered around a real-time 3D interactive eye interface.

---

## 1. Quick Start

### Prerequisites
- Python 3.11+ with project dependencies installed
- Node.js & npm (only needed if modifying `apps/frontend/`)
- A `.env` file in `d:\netra\.env` containing your Gemini API key:
  ```env
  GEMINI_API_KEY=your_gemini_api_key_here
  ```

### Start the Server
```powershell
uvicorn api.main:app --reload
```
- **3D Eye Command Centre**: `http://127.0.0.1:8000`
- **Classic Single-File Dashboard**: `http://127.0.0.1:8000/classic`
- **API Docs (Swagger)**: `http://127.0.0.1:8000/docs`

### Frontend Development Mode (Optional)
```powershell
npm --prefix apps/frontend run dev
```
Vite proxies API calls to `http://127.0.0.1:8000`. To rebuild the production bundle served at `/`:
```powershell
npm --prefix apps/frontend run build
```

---

## 2. The 3D Eye & Iris Design System

The central 3D eye (`EyeScene`) is a live WebGL/Three.js scene whose iris shaders, embedded 3D neural pathways, pupil dilation, lighting, and orbital particles respond directly to NETRA's state.

### Six Iris Variations
You can switch iris designs manually from the **Iris Design Palette** bar above the Command Bar, or let NETRA transition automatically based on system activity:

| Design | State | Colours | Behaviour |
| :--- | :--- | :--- | :--- |
| **AETHER** | `IDLE / STANDBY` | Ice blue, silver, subtle gold | Calm ambient movement, occasional impulses |
| **VOLT** | `PROCESSING` | Electric cyan & deep blue | Faster travelling impulses, slight pupil contraction |
| **ORACLE** | `DEEP ANALYSIS` | Violet & deep purple | High neural activation, deeper analysis mode |
| **AURORA** | `SUCCESS` | Emerald green & gold | Bright completion pulse upon task/search finish |
| **RAGNAR** | `ERROR` | Crimson red & orange | Alert state with error flicker modulation |
| **NEXUS** | `ADAPTIVE` | Cyan, violet, gold & emerald | Smoothly shifting multicolour neural sectors |

- **`NEURAL: ON / OFF`**: Toggles the embedded 3D neural network and impulse particles while keeping the photorealistic radial iris fibres visible.
- **Gaze Tracking**: The eye subtly follows your pointer and looks downward toward the Command Bar when you focus or type.
- **Sleep / Wake**: Click the power icon (top-right) to collapse the HUD into the pupil; click **WAKE NETRA** to restore.

---

## 3. Command Bar: Modes, Model Tiers & Voice

The bottom Command Bar controls how your prompt is executed:

### Execution Modes
1. **`SEARCH`** *(Default)* — **AI Search Engine** (`POST /search`)
   - Queries live web search (`DDGS`), falls back to Wikipedia Search API if needed, checks NETRA's local shared memory, and synthesizes a cited answer (`[1]`, `[2]`, ...) using Gemini.
2. **`PLAN`** — **Multi-Agent Planner** (`POST /jobs` with `mode="plan"`)
   - Decomposes complex goals across multiple specialist agents and streams live step-by-step progress over Server-Sent Events (`/jobs/{job_id}/stream`).
3. **`TASK`** — **Direct Execution** (`POST /task`)
   - Runs a single task directly through the Neural Orchestrator or your selected module/agent.

### Model Tiers (`FAST` · `BALANCED` · `PRO`)
Click the amber tier pill next to the mode selector to cycle between Gemini tiers (defined in `core/llm.py`):
- **`FAST`**: Prefers `gemini-3.5-flash-lite` (lowest latency).
- **`BALANCED`**: Prefers `gemini-3.5-flash` (default).
- **`PRO`**: Prefers `gemini-3.5-pro` with Flash fallback (complex reasoning).

### Voice Input & Shortcuts
- **Microphone Button**: Uses the browser's Web Audio API to visualize live voice amplitude and Web Speech API (where supported) to dictate directly into the Command Bar.
- **`Ctrl + K` (or `Cmd + K`)**: Opens the **Quick Command Palette** to jump to any module, agent, plugin, or saved workflow template.

---

## 4. Modules & Specialist Agents

### Left `MODULES` Panel
- **Chat**: Auto-routes prompts via the Neural Orchestrator.
- **Knowledge Engine / Research**: Routes to `research` (web search, page fetching, arXiv papers, memory/graph).
- **Analysis**: Routes to `data` (CSV inspection, profiling, cleaning, feature engineering, charts).
- **Automation**: Opens recurring schedules & external webhook builder.
- **Vision**: Routes to `vision` (image/chart inspection).
- **Code Assistant**: Routes to `code` (reading/writing/editing workspace files, running Python).
- **Memory**: Opens shared memory search & interactive NetworkX Knowledge Graph.
- **System**: Opens Neural Router predictor, human-in-the-loop approvals, and RBAC audit logs.

### Core 8 Agents (`agents/`) & Plugins (`plugins/`)
- Core agents: `research`, `code`, `data`, `ml`, `vision`, `deploy`, `security`, and `eval`.
- Custom plugins live in `plugins/*.py` (e.g. `plugins/writer.py`) and can be reloaded via `POST /plugins/reload`.

---

## 5. Reading Outputs & Using the Inspector

### Right `WORKSPACE FEED` Panel
Organized into three clean tabs:
1. **`OUTPUT`**: Renders headings, lists, inline code, copyable code blocks, and clickable `[1]` citation badges.
   - Use **COPY** to copy the full response, or **EXPAND** to open the wide two-column **Sorted Output View** modal.
2. **`SOURCES`**: Lists every numbered `[1]`, `[2]` web and memory source with snippets and external links.
3. **`ACTIVITY`**: Shows the active module, status, progress bar, live SSE pipeline steps, and recent system events.

### `INSPECTOR` Drawer
Click **INSPECTOR** (top-right of `WORKSPACE FEED`) to access full workspace utilities:
- **Workspace Files & Dropzone**: Drag-and-drop files (up to 10 MB) into `workspace/`, preview code with **Side-by-Side Diff**, and view generated PNG/JPG charts in an **Image Lightbox**.
- **Saved Workflow Templates**: Run built-in or custom saved multi-agent templates (`GET/POST/DELETE /templates`).
- **Memory & Knowledge Graph**: Search persistent memory chunks (`GET /memory/search`) and explore entity relationships (`GET /graph`) with zoom & node filtering.
- **Automations & Webhooks**: Create cron schedules (`GET/POST/DELETE /schedules`), trigger them on demand, and copy/test `POST /webhooks/{hook_name}` payloads.
- **Systems & Governance**: Test the Neural Orchestrator (`GET /router/predict`), retrain it (`POST /router/train`), approve/deny sensitive tool calls (`POST /approvals/{id}`), and view `GET /admin/audit`.

---

## 6. Security, RBAC & Approvals

- **Local Dev vs Production**:
  - When `NETRA_API_KEY` and `NETRA_RBAC_KEYS` are unset and `NETRA_ENV` is not `production`, local requests run as `admin`.
  - Set `NETRA_ENV=production` to **fail closed** (`503`) if no auth keys are configured.
- **Multi-User RBAC (`NETRA_RBAC_KEYS`)**:
  - Supports `viewer < runner < admin` roles via `X-API-Key` or `Authorization: Bearer <token>`.
  - Enter your token in the **Settings** modal (gear icon in the top-right) when auth is enabled.
- **Webhook HMAC Verification (`NETRA_WEBHOOK_SECRET`)**:
  - External callers can sign `POST /webhooks/{hook_name}` bodies with `X-Webhook-Signature: sha256=<hmac_sha256_hex>`.
- **Human-in-the-Loop Approvals**:
  - State-changing tools (`write_file`, `edit_workspace_file`, `run_python`, `clean_dataset`, `train_and_compare`, `prepare_dockerfile`, etc.) pause for admin approval when flagged.
- **Docker Code Sandbox (`NETRA_DOCKER_SANDBOX=1`)**:
  - Runs `run_python` inside an isolated `--network=none --memory=256m --cpus=0.5 --read-only` container when Docker is installed.

---

## 7. Running Automated Tests

```powershell
python -m evals.test_workflows_ux
python -m evals.test_security
python -m evals.test_rbac_migrations
python -m evals.test_efficiency
```
