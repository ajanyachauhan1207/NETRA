# NETRA — Neural Engine for Thinking, Research & Autonomy

A modular multi-agent AI ecosystem built with LangGraph, FastAPI, and Gemini. NETRA Core interprets goals, decomposes them into multi-step plans, routes work across eight specialist domains, enforces human approval checkpoints for side-effect tools, and tracks grounding, memory, and knowledge relationships.

## Specialist Agents

| Agent | Module | Role |
| --- | --- | --- |
| **Research** | `agents/research.py` | Web search, page reading, memory recall, cited synthesis |
| **Code** | `agents/code.py` | Sandboxed Python authoring, execution, debugging, tests |
| **Data** | `agents/data.py` | CSV profiling, outlier/missing detection, cleaning logs, correlations |
| **ML** | `agents/ml.py` | Model training, 5-fold CV comparison, holdout scoring, permutation importance |
| **Vision** | `agents/vision.py` | Multimodal OCR, chart/screenshot/PDF inspection |
| **Deploy** | `agents/deploy.py` | Dockerfiles, `.env.example` templates, health checks, log diagnostics |
| **Security** | `agents/security.py` | Secret scanning, risky code rules, dependency & tool-permission audits |
| **Eval** | `agents/eval_agent.py` | Grounding checks (numbers, URLs) and LLM-as-judge verification |

## Architecture

- `core/` — Orchestrator (`orchestrator.py`), multi-step planner (`planner.py`), base agent with token/timeout budgets (`agent.py`), tiered LLM client (`llm.py`), typed contracts (`models.py`), approval policies (`policies.py`), hybrid TF-IDF memory (`memory.py`), knowledge graph (`knowledge_graph.py`), and sandboxed tools (`tools.py`, `data_tools.py`, `ml_tools.py`, `vision_tools.py`, `deploy_tools.py`, `sec_tools.py`).
- `api/main.py` — FastAPI backend serving the dashboard (`/`), `/health`, `/task`, `/plan`, `/approvals`, `/metrics`, `/graph`, and `/memory/*`.
- `apps/web/index.html` — NETRA Control Center dashboard.
- `evals/` — Deterministic offline test suites and live grounding benchmarks.

## Quickstart

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000/` for the **NETRA Control Center** dashboard, or run with Docker:

```bash
docker compose up --build
```

## Testing

Run all offline deterministic test suites:

```bash
python -m evals.run_all
```
