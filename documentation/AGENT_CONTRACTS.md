# NETRA 2.0 — Agent Contracts

## Eight Logical Specialist Capabilities
1. `research` (`agents/research.py`) — Web/arXiv search, memory recall, cited synthesis.
2. `code` (`agents/code.py`) — Workspace file CRUD, Python execution, debugging.
3. `data` (`agents/data.py`) — CSV inspection, cleaning, correlation, feature engineering, charts.
4. `ml` (`agents/ml.py`) — Profiling, model training/tuning, explainability, predictions.
5. `vision` (`agents/vision.py`) — Visual metadata, OCR/image analysis, table extraction, audio analysis.
6. `eval` (`agents/eval_agent.py`) — Grounding verification, numeric/URL checking, LLM-as-judge (`EvaluationAgent`).
7. `deploy` (`agents/deploy.py`) — Dockerfiles, compose, env templates, CI workflows, health checks.
8. `security` (`agents/security.py`) — Secret scanning, AST risk analysis, dependency/OSV checks, tool auditing.

## Standardized Contract
- **Input**: `TaskState` + CIE `ContextPackage` (profile-scoped token budget, isolated layers, `AgentHandoff`s).
- **Output**: `StructuredAgentResult` (`task_id`, `agent`, `status`, `summary`, `evidence`, `artifacts`, `warnings`, `uncertainty`, `tool_calls`, `seconds`, `tokens`).
- **Safety**: `require_approval` forwarded across all agents; `SENSITIVE_TOOLS` gated by `core/policies.py`.
