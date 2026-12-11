# NETRA 2.0 — Performance Plan

## Tracked Metrics (`core/observability.py`)
- Request latency (`p50`, `p95`, `p99`), TTFT, Time to First Useful Output (`ttf_useful_ms`).
- Per-agent & per-model latency, input tokens, output tokens, API calls/request.
- Retry rate, cache hit rate, failure rate, estimated USD cost per request.

## Configurable Budgets (`nmo/schemas.py` & env)
- Token budgets: per-agent via `cie/profiles.py` (`NETRA_CIE_BUDGET_<AGENT>`), global via `NETRA_MAX_TOKENS`.
- Time budgets: per-node timeout + overall request deadline (`NETRA_TIMEOUT_SECONDS`).
- Concurrency: bounded `asyncio.Semaphore` (`max_concurrent_agents=4`).
- Model calls & retries: bounded `max_retries=2` with exponential backoff + jitter; zero retries on permanent errors.

## Benchmarks (`evals/benchmark_netra2.py`)
- Measures simple (`DIRECT`), moderate (`PARALLEL`), and complex (`HYBRID`) workflows against legacy sequential concatenation without fabricating external API numbers.
