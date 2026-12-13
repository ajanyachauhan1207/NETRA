# Chapter 2: How NETRA Works

Let's follow **one real user request** from the moment you press Enter in the browser until the answer appears on your screen.

```mermaid
flowchart LR
  A["1. You type a prompt in React UI"] --> B["2. netra.ts sends HTTP / SSE request"]
  B --> C["3. FastAPI Middleware (Trace ID + RBAC check)"]
  C --> D{"4. Search or Task/Plan?"}
  D -->|Search| E["core/search_engine.py (DuckDuckGo + Gemini Stream)"]
  D -->|Task / Plan| F["core/jobs.py -> core/orchestrator.py"]
  E & F --> G["NIC 2.0 runs quietly in Shadow Mode"]
  F --> H["LangGraph picks Specialist Agent"]
  H --> I["Agent uses Tools + Gemini API"]
  E & I --> J["5. Answer streams back to UI + Eye & MITHI react"]
```

---

## Step-by-Step Journey

### 1. What is it?
This is the **request lifecycle** — the exact path data travels between your browser (Frontend) and your Python server (Backend).

### 2. Why does NETRA need it?
Without a clear pipeline, the UI would freeze while waiting for AI answers, secrets wouldn't be protected, and we wouldn't know which agent ran or how long it took.

### 3. How does it work?
1. **User Input (`App.tsx` & `CommandBar.tsx`)**: You type a message and pick a mode (`Search`, `Plan`, or `Task`). The frontend fires an event on `netraEventBridge` (`AI_LISTENING`), which makes the 3D Eye glow and tells MITHI (the pixel parrot) to fly toward the search bar.
2. **Sending the Request (`apps/frontend/src/lib/netra.ts`)**:
   - In **Search mode**, the frontend calls `POST /search/stream`.
   - In **Task/Plan mode**, it calls `POST /jobs` (which starts a background job) and listens to `GET /jobs/{job_id}/stream`.
   - Both use **SSE (Server-Sent Events)** — a one-way live pipe from server to browser so words appear as they are generated.
3. **Security Guard (`api/main.py` & `core/rbac.py`)**: FastAPI's `trace_and_timing` middleware gives the request a tracking ID (`X-Trace-ID`), checks rate limits, and verifies your API key/role (`viewer`, `runner`, or `admin`).
4. **Shadow Check (`nic/serving/adapter.py`)**: NIC 2.0 predicts the best agent, model tier, and search mode, then logs that prediction to `logs/nic_shadow.jsonl`. Because it's in `shadow` mode, it does **not** change the live route.
5. **Routing & Agent Execution (`core/orchestrator.py`)**:
   - `choose_agent()` checks high-confidence local ML routing (`neural_router`) → keyword tie-breaker → fast Gemini router fallback.
   - LangGraph runs the chosen specialist (e.g., `CodeAgent` or `ResearchAgent`), which calls Gemini (`core/llm.py`) and safe workspace tools (`core/tools.py`).
6. **Streaming Back & Logging (`core/router_outcomes.py`)**: The answer streams to your screen, `netraEventBridge` emits `AI_SUCCESS`, MITHI celebrates, and actual latency/tokens are saved to `logs/routing_outcomes.jsonl`.

*(Note: NETRA also has newer `/v2/orchestrate` and `/rag/*` routes in `api/main.py` for parallel DAG execution and document RAG, which work in the backend and tests, though the React UI still uses the v1 routes above.)*

### 4. Real-world example
Ordering food through an app:
- You tap "Order" (**Frontend**) → Order goes to the restaurant counter (**FastAPI**), where they check your receipt (**RBAC**) → The kitchen manager (**Orchestrator**) assigns the pizza chef (**CodeAgent**) or salad chef (**ResearchAgent**) → You see "Preparing → Baking → Ready" live updates (**SSE Streaming**).

### 5. Where is it in my code?
- Frontend request sender: `streamSearch()` & `streamJob()` in [apps/frontend/src/lib/netra.ts](file:///d:/netra/apps/frontend/src/lib/netra.ts#L410)
- Backend middleware & routes: [api/main.py](file:///d:/netra/api/main.py#L95)
- LangGraph routing: `choose_agent()` & `run_task()` in [core/orchestrator.py](file:///d:/netra/core/orchestrator.py#L112)

### 6. What should I remember?
- NETRA uses **HTTP + SSE** for streaming (it does **not** use WebSockets).
- Every live UI request runs **NIC 2.0 in Shadow Mode** alongside the existing v1 router.
- Background jobs (`POST /jobs`) prevent the web server from freezing during long tasks.
