"""Thread-safe in-process performance telemetry for NETRA."""

from collections import deque
import threading
import time
from typing import Any

_LOCK = threading.Lock()
_MAX_SAMPLES = 200

_TIMERS: dict[str, deque[float]] = {
    "classification_ms": deque(maxlen=_MAX_SAMPLES),
    "gemini_api_ms": deque(maxlen=_MAX_SAMPLES),
    "ttft_ms": deque(maxlen=_MAX_SAMPLES),
    "search_ms": deque(maxlen=_MAX_SAMPLES),
    "memory_ms": deque(maxlen=_MAX_SAMPLES),
    "agent_ms": deque(maxlen=_MAX_SAMPLES),
    "request_ms": deque(maxlen=_MAX_SAMPLES),
}

_COUNTERS: dict[str, int] = {
    "tokens_input": 0,
    "tokens_output": 0,
    "tokens_total": 0,
    "retries_total": 0,
    "requests_total": 0,
}

_CACHE_STATS: dict[str, dict[str, int]] = {
    "search": {"hits": 0, "misses": 0},
    "memory": {"hits": 0, "misses": 0},
    "router": {"hits": 0, "misses": 0},
}

_MODELS_USED: dict[str, int] = {}
_ROUTER_STATS: dict[str, dict[str, int]] = {
    "agents": {},
    "tiers": {},
    "fallbacks": {"high_direct": 0, "medium_tiebreak": 0, "low_llm": 0, "keyword": 0},
    "confidence_bands": {"high": 0, "medium": 0, "low": 0},
}
_STARTED_AT = time.time()


def record_latency(metric: str, ms: float) -> None:
    """Record a latency sample in milliseconds."""
    val = max(0.0, float(ms))
    with _LOCK:
        buf = _TIMERS.get(metric)
        if buf is None:
            buf = deque(maxlen=_MAX_SAMPLES)
            _TIMERS[metric] = buf
        buf.append(val)


def record_tokens(prompt_tokens: int = 0, output_tokens: int = 0, model: str | None = None) -> None:
    """Record Gemini token usage and model call count."""
    inp = max(0, int(prompt_tokens or 0))
    out = max(0, int(output_tokens or 0))
    with _LOCK:
        _COUNTERS["tokens_input"] += inp
        _COUNTERS["tokens_output"] += out
        _COUNTERS["tokens_total"] += inp + out
        if model:
            _MODELS_USED[model] = _MODELS_USED.get(model, 0) + 1


def record_retry(count: int = 1) -> None:
    """Increment retry counter."""
    with _LOCK:
        _COUNTERS["retries_total"] += max(0, int(count))


def record_request() -> None:
    """Increment total tracked request counter."""
    with _LOCK:
        _COUNTERS["requests_total"] += 1


def record_cache(cache_name: str, hit: bool) -> None:
    """Record a cache hit or miss for a named subsystem."""
    with _LOCK:
        bucket = _CACHE_STATS.setdefault(cache_name, {"hits": 0, "misses": 0})
        bucket["hits" if hit else "misses"] += 1


def record_router_decision(
    agent: str,
    tier: str,
    band: str,
    route_source: str,
) -> None:
    """Record neural router agent, tier, confidence band, and fallback usage."""
    with _LOCK:
        if agent:
            _ROUTER_STATS["agents"][agent] = _ROUTER_STATS["agents"].get(agent, 0) + 1
        if tier:
            _ROUTER_STATS["tiers"][tier] = _ROUTER_STATS["tiers"].get(tier, 0) + 1
        if band in _ROUTER_STATS["confidence_bands"]:
            _ROUTER_STATS["confidence_bands"][band] += 1
        if route_source in _ROUTER_STATS["fallbacks"]:
            _ROUTER_STATS["fallbacks"][route_source] += 1


def _summarize(samples: list[float]) -> dict[str, float | int]:
    if not samples:
        return {"count": 0, "avg_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0, "last_ms": 0.0}
    ordered = sorted(samples)
    p95_idx = min(len(ordered) - 1, int(0.95 * (len(ordered) - 1)))
    return {
        "count": len(samples),
        "avg_ms": round(sum(samples) / len(samples), 2),
        "p95_ms": round(ordered[p95_idx], 2),
        "max_ms": round(ordered[-1], 2),
        "last_ms": round(samples[-1], 2),
    }


def snapshot() -> dict[str, Any]:
    """Return a JSON-serializable snapshot of all performance telemetry."""
    with _LOCK:
        latencies = {k: _summarize(list(v)) for k, v in _TIMERS.items()}
        counters = dict(_COUNTERS)
        caches = {}
        total_hits = 0
        total_misses = 0
        for name, st in _CACHE_STATS.items():
            h, m = st["hits"], st["misses"]
            total_hits += h
            total_misses += m
            tot = h + m
            caches[name] = {
                "hits": h,
                "misses": m,
                "hit_rate": round(h / tot, 4) if tot else 0.0,
            }
        tot_all = total_hits + total_misses
        return {
            "uptime_seconds": round(time.time() - _STARTED_AT, 1),
            "latencies": latencies,
            "counters": counters,
            "caches": caches,
            "overall_cache_hit_rate": round(total_hits / tot_all, 4) if tot_all else 0.0,
            "models_used": dict(_MODELS_USED),
            "router": {k: dict(v) for k, v in _ROUTER_STATS.items()},
        }


def reset() -> None:
    """Reset in-memory telemetry (for tests/benchmarks)."""
    with _LOCK:
        for buf in _TIMERS.values():
            buf.clear()
        for k in _COUNTERS:
            _COUNTERS[k] = 0
        for st in _CACHE_STATS.values():
            st["hits"] = 0
            st["misses"] = 0
        _MODELS_USED.clear()
        _ROUTER_STATS["agents"].clear()
        _ROUTER_STATS["tiers"].clear()
        for k in _ROUTER_STATS["fallbacks"]:
            _ROUTER_STATS["fallbacks"][k] = 0
        for k in _ROUTER_STATS["confidence_bands"]:
            _ROUTER_STATS["confidence_bands"][k] = 0
