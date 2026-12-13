# Chapter 5: Understanding the Backend

## What is a Backend?

### 1. What is it?
The **backend** is the behind-the-scenes Python program running on your server (port `8000`). The user never sees it directly, but it does all the heavy thinking, security checks, database saving, and AI API calls.

### 2. Why does NETRA need it?
You cannot put secret API keys (`GEMINI_API_KEY`) or PyTorch neural networks inside a browser tab — anyone could steal your key, and browsers can't safely run Python scripts or SQLite databases.

### 3. How does it work?
NETRA's backend has four main layers:
1. **API Layer (`api/main.py`)**: Listens for HTTP requests (`/search/stream`, `/jobs`, `/nic/recommend`, `/v2/orchestrate`, `/rag/*`).
2. **Orchestration Layer (`core/orchestrator.py`, `core/planner.py`, `nmo/nmo_engine.py`)**: Decides which specialist agent(s) should run and in what order.
3. **AI & Context Layer (`nic/`, `cie/`, `rag/`, `core/llm.py`, `core/model_gateway.py`)**: Runs local ML predictions, builds minimal context (`CIE`), retrieves document chunks (`RAG`), and calls Gemini/OpenRouter.
4. **Safety & Storage Layer (`core/rbac.py`, `core/policies.py`, `core/tools.py`, `core/db.py`)**: Checks permissions, asks approval before risky Python/file writes, and saves data in SQLite/PostgreSQL.

### 4. Real-world example
A restaurant kitchen: the **API** is the order window, the **Orchestrator** is the head chef, the **Agents** are station chefs, and **SQLite** is the pantry/ledger.

### 5. Where is it in my code?
- Server entry point: [api/main.py](file:///d:/netra/api/main.py)
- LLM caller: [core/llm.py](file:///d:/netra/core/llm.py) & [core/model_gateway.py](file:///d:/netra/core/model_gateway.py)
- Database helper: [core/db.py](file:///d:/netra/core/db.py)

### 6. What should I remember?
- FastAPI connects HTTP URLs to Python functions using decorators like `@app.post("/task")`.
- Long tasks run in background threads (`core/jobs.py`) or async tasks (`core/execution_engine.py`) so other users aren't blocked.
