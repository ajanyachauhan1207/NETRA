"""CIE Performance Monitoring: thread-safe per-agent token, compression, latency, and cost metrics."""

import threading
from typing import Any

# Conservative blended USD per 1M tokens estimate for monitoring (input / output)
_TIER_RATES_PER_1M = {
    "fast": (0.10, 0.40),
    "balanced": (0.75, 3.75),
    "pro": (2.00, 12.00),
}


class CIEMetricsTracker:
    """Tracks CIE token savings, retrieval accuracy, latency, completion, rework, and cost."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_agent: dict[str, dict[str, Any]] = {}
        self._totals: dict[str, Any] = {
            "contexts_built": 0,
            "cache_hits": 0,
            "cache_misses": 0,
            "expansions": 0,
            "raw_context_tokens": 0,
            "compressed_context_tokens": 0,
            "tasks_completed": 0,
            "tasks_total": 0,
            "rework_count": 0,
            "estimated_cost_usd": 0.0,
        }

    def record_context_build(
        self,
        *,
        agent_id: str,
        raw_tokens: int,
        compressed_tokens: int,
        cache_hit: bool,
        validation_passed: bool,
    ) -> None:
        with self._lock:
            self._totals["contexts_built"] += 1
            self._totals["cache_hits" if cache_hit else "cache_misses"] += 1
            self._totals["raw_context_tokens"] += max(0, int(raw_tokens))
            self._totals["compressed_context_tokens"] += max(0, int(compressed_tokens))
            ag = self._by_agent.setdefault(
                agent_id,
                {
                    "contexts_built": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "raw_context_tokens": 0,
                    "compressed_context_tokens": 0,
                    "latency_ms_sum": 0.0,
                    "runs": 0,
                    "completed": 0,
                    "reworks": 0,
                    "expansions": 0,
                    "validation_passes": 0,
                    "cost_usd": 0.0,
                },
            )
            ag["contexts_built"] += 1
            ag["raw_context_tokens"] += max(0, int(raw_tokens))
            ag["compressed_context_tokens"] += max(0, int(compressed_tokens))
            if validation_passed:
                ag["validation_passes"] += 1

    def record_expansion(self, agent_id: str, added_tokens: int) -> None:
        with self._lock:
            self._totals["expansions"] += 1
            self._totals["compressed_context_tokens"] += max(0, int(added_tokens))
            ag = self._by_agent.setdefault(
                agent_id,
                {
                    "contexts_built": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "raw_context_tokens": 0,
                    "compressed_context_tokens": 0,
                    "latency_ms_sum": 0.0,
                    "runs": 0,
                    "completed": 0,
                    "reworks": 0,
                    "expansions": 0,
                    "validation_passes": 0,
                    "cost_usd": 0.0,
                },
            )
            ag["expansions"] += 1

    def record_execution(
        self,
        *,
        agent_id: str,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float,
        completed: bool,
        rework: bool = False,
        tier: str = "balanced",
    ) -> None:
        in_rate, out_rate = _TIER_RATES_PER_1M.get(tier, _TIER_RATES_PER_1M["balanced"])
        cost = (max(0, input_tokens) * in_rate + max(0, output_tokens) * out_rate) / 1_000_000.0
        with self._lock:
            self._totals["tasks_total"] += 1
            if completed:
                self._totals["tasks_completed"] += 1
            if rework:
                self._totals["rework_count"] += 1
            self._totals["estimated_cost_usd"] = round(self._totals["estimated_cost_usd"] + cost, 6)
            ag = self._by_agent.setdefault(
                agent_id,
                {
                    "contexts_built": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "raw_context_tokens": 0,
                    "compressed_context_tokens": 0,
                    "latency_ms_sum": 0.0,
                    "runs": 0,
                    "completed": 0,
                    "reworks": 0,
                    "expansions": 0,
                    "validation_passes": 0,
                    "cost_usd": 0.0,
                },
            )
            ag["runs"] += 1
            ag["input_tokens"] += max(0, int(input_tokens))
            ag["output_tokens"] += max(0, int(output_tokens))
            ag["latency_ms_sum"] += max(0.0, float(latency_ms))
            if completed:
                ag["completed"] += 1
            if rework:
                ag["reworks"] += 1
            ag["cost_usd"] = round(ag["cost_usd"] + cost, 6)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            raw = self._totals["raw_context_tokens"]
            comp = self._totals["compressed_context_tokens"]
            ratio = round(comp / raw, 4) if raw > 0 else 1.0
            total_tasks = self._totals["tasks_total"]
            by_agent_out = {}
            for aid, ag in self._by_agent.items():
                runs = max(1, ag["runs"])
                c_built = max(1, ag["contexts_built"])
                by_agent_out[aid] = {
                    **ag,
                    "avg_latency_ms": round(ag["latency_ms_sum"] / runs, 2) if ag["runs"] else 0.0,
                    "completion_rate": round(ag["completed"] / runs, 4) if ag["runs"] else 0.0,
                    "rework_rate": round(ag["reworks"] / runs, 4) if ag["runs"] else 0.0,
                    "retrieval_accuracy": round(ag["validation_passes"] / c_built, 4) if ag["contexts_built"] else 0.0,
                }
            return {
                **self._totals,
                "context_compression_ratio": ratio,
                "token_reduction_pct": round((1.0 - ratio) * 100.0, 2) if raw > 0 else 0.0,
                "task_completion_rate": round(self._totals["tasks_completed"] / total_tasks, 4) if total_tasks else 0.0,
                "rework_rate": round(self._totals["rework_count"] / total_tasks, 4) if total_tasks else 0.0,
                "by_agent": by_agent_out,
            }


_DEFAULT_METRICS = CIEMetricsTracker()


def get_cie_metrics() -> CIEMetricsTracker:
    """Return the process-wide CIE metrics tracker."""
    return _DEFAULT_METRICS
