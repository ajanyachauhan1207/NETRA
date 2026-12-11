"""NETRA 2.0 Observability: p50/p95/p99 latencies, TTFT, tokens, cost, cache & failure rates."""

from collections import deque
import threading
from typing import Any


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 2)


class ObservabilityTracker:
    """Thread-safe performance & cost observability across requests, agents, and models."""

    def __init__(self, max_samples: int = 500) -> None:
        self._lock = threading.Lock()
        self._request_latencies: deque[float] = deque(maxlen=max_samples)
        self._ttft: deque[float] = deque(maxlen=max_samples)
        self._ttf_useful: deque[float] = deque(maxlen=max_samples)
        self._by_agent: dict[str, dict[str, Any]] = {}
        self._by_model: dict[str, dict[str, Any]] = {}
        self._totals = {
            "requests": 0,
            "failures": 0,
            "retries": 0,
            "api_calls": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_usd": 0.0,
        }

    def record_model_call(
        self,
        *,
        model_id: str,
        latency_ms: float,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
        failed: bool = False,
    ) -> None:
        with self._lock:
            self._totals["api_calls"] += 1
            self._totals["input_tokens"] += max(0, input_tokens)
            self._totals["output_tokens"] += max(0, output_tokens)
            self._totals["cost_usd"] = round(self._totals["cost_usd"] + max(0.0, cost_usd), 6)
            m = self._by_model.setdefault(
                model_id,
                {"calls": 0, "failures": 0, "latency_ms_sum": 0.0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
            )
            m["calls"] += 1
            if failed:
                m["failures"] += 1
            m["latency_ms_sum"] += max(0.0, latency_ms)
            m["input_tokens"] += max(0, input_tokens)
            m["output_tokens"] += max(0, output_tokens)
            m["cost_usd"] = round(m["cost_usd"] + max(0.0, cost_usd), 6)

    def record_agent_run(self, *, agent_id: str, latency_ms: float, tokens: int, failed: bool = False) -> None:
        with self._lock:
            ag = self._by_agent.setdefault(
                agent_id,
                {"runs": 0, "failures": 0, "latency_ms_sum": 0.0, "tokens": 0},
            )
            ag["runs"] += 1
            if failed:
                ag["failures"] += 1
            ag["latency_ms_sum"] += max(0.0, latency_ms)
            ag["tokens"] += max(0, tokens)

    def record_request_summary(
        self,
        *,
        total_ms: float,
        ttft_ms: float | None = None,
        ttf_useful_ms: float | None = None,
        failed: bool = False,
        retries: int = 0,
        cache_hit: bool = False,
    ) -> None:
        with self._lock:
            self._totals["requests"] += 1
            if failed:
                self._totals["failures"] += 1
            self._totals["retries"] += max(0, retries)
            self._totals["cache_hits" if cache_hit else "cache_misses"] += 1
            self._request_latencies.append(max(0.0, total_ms))
            if ttft_ms is not None:
                self._ttft.append(max(0.0, ttft_ms))
            if ttf_useful_ms is not None:
                self._ttf_useful.append(max(0.0, ttf_useful_ms))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            reqs = max(1, self._totals["requests"])
            c_total = self._totals["cache_hits"] + self._totals["cache_misses"]
            lats = sorted(self._request_latencies)
            ttfts = sorted(self._ttft)
            ttfu = sorted(self._ttf_useful)
            return {
                "totals": dict(self._totals),
                "rates": {
                    "failure_rate": round(self._totals["failures"] / reqs, 4) if self._totals["requests"] else 0.0,
                    "retry_rate": round(self._totals["retries"] / reqs, 4) if self._totals["requests"] else 0.0,
                    "cache_hit_rate": round(self._totals["cache_hits"] / c_total, 4) if c_total else 0.0,
                    "api_calls_per_request": round(self._totals["api_calls"] / reqs, 2) if self._totals["requests"] else 0.0,
                    "cost_per_request_usd": round(self._totals["cost_usd"] / reqs, 6) if self._totals["requests"] else 0.0,
                },
                "latency_ms": {
                    "p50": _percentile(lats, 50),
                    "p95": _percentile(lats, 95),
                    "p99": _percentile(lats, 99),
                    "ttft_p50": _percentile(ttfts, 50),
                    "ttf_useful_p50": _percentile(ttfu, 50),
                },
                "by_agent": {
                    k: {**v, "avg_latency_ms": round(v["latency_ms_sum"] / max(1, v["runs"]), 2)}
                    for k, v in self._by_agent.items()
                },
                "by_model": {
                    k: {**v, "avg_latency_ms": round(v["latency_ms_sum"] / max(1, v["calls"]), 2)}
                    for k, v in self._by_model.items()
                },
            }


_DEFAULT_OBSERVABILITY = ObservabilityTracker()


def get_observability() -> ObservabilityTracker:
    """Return the process-wide ObservabilityTracker singleton."""
    return _DEFAULT_OBSERVABILITY
