# NETRA

Modular multi-agent system. NETRA Core is a LangGraph orchestrator that routes each task to one agent. This skeleton wires two dummy agents: research and code.

## Layout

- `core/` — shared Pydantic models and the orchestrator
- `agents/` — one file per agent (`research.py`, `code.py`)
- `api/` — FastAPI app

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

From the project root:

```bash
uvicorn api.main:app --reload
```

## POST /task

Research (default route):

```bash
curl -X POST http://127.0.0.1:8000/task -H "Content-Type: application/json" -d "{\"task\": \"summarize langgraph routing\"}"
```

Code (task text contains words such as `code`, `implement`, `function`, `bug`, `refactor`, or `script`):

```bash
curl -X POST http://127.0.0.1:8000/task -H "Content-Type: application/json" -d "{\"task\": \"implement a hello function\"}"
```

Response:

```json
{
  "task": "implement a hello function",
  "agent": "code",
  "result": "[code] Sketch for: implement a hello function"
}
```
