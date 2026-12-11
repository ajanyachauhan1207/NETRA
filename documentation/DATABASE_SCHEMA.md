# NETRA 2.0 — Database Schema

## Existing Relational Tables (`memory/netra.db` / PostgreSQL)
- `jobs (job_id PK, mode, task, status, created_at, finished_at, result_json, error)`
- `approvals (approval_id PK, agent, tool, args_json, reason, task, status, note, created_at)`
- `chunks (chunk_id PK, kind, source, text, created)`
- `audit_log`, `schedules`, `workflow_templates`, `schema_migrations`

## NETRA 2.0 Extensions
- **Artifact Registry (`core/artifacts.py`)**: Versioned in-process/file-backed metadata (`artifact_id`, `task_id`, `path`, `version`, `sha256`, `bytes`, `producer_agent`, `created_at`).
- **Execution Task State (`core/execution_engine.py`)**: Tracked per-node (`node_id`, `task_id`, `agent_id`, `state`: `PENDING | RUNNING | COMPLETED | FAILED | TIMED_OUT | CANCELLED`, `started_at`, `finished_at`, `latency_ms`, `tokens`, `error`).
- **Telemetry & Outcomes**: `logs/routing_outcomes.jsonl`, `logs/nic_shadow.jsonl`, `logs/runs.jsonl`.
