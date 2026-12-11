# NETRA 2.0 — API Contracts

## Preserved v1 Endpoints (`api/main.py`)
- `GET /`, `GET /health`, `GET /metrics`, `GET /telemetry`, `GET /plugins`
- `POST /task`, `POST /plan`, `POST /jobs`, `GET /jobs/{job_id}/stream`
- `POST /search`, `POST /search/stream`, `POST /output/refine`
- `GET /nic/status`, `POST /nic/recommend`, `GET /nic/shadow`, `POST /nic/mode`, `GET /nic/benchmark`
- `GET /cie/metrics`, `GET /cie/profiles`

## NETRA 2.0 Endpoints (`/v2/*`)
- `POST /v2/orchestrate` (`runner`): Runs `NIC -> NMO -> ExecutionEngine` and returns structured `OrchestrationResponse` (with `classification`, `plan`, `node_states`, `artifacts`, `result`, `metrics`).
- `POST /v2/orchestrate/stream` (`runner`): SSE stream emitting `request_accepted`, `classification_completed`, `agent_started`, `agent_completed`, `content_delta`, `synthesis_started`, `final_completed`, `execution_failed`.
- `GET /v2/models` (`viewer`): Returns `ModelRegistry` catalog and `ModelGateway` provider health/circuit-breaker status.
- `GET /v2/observability` (`viewer`): Returns p50/p95/p99 latencies, TTFT, per-agent/per-model tokens, cost, cache hit rate, retry rate, and failure rate.
