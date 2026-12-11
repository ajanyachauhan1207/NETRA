"""NIC shadow-mode comparison & telemetry schema."""

import json
from pathlib import Path
import threading
import time
from pydantic import BaseModel

_LOCK = threading.Lock()
_RECENT_SHADOW: list[dict] = []
_MAX_SHADOW = 200


class NICShadowRecord(BaseModel):
    request_id: str | None = None
    ts: float
    task_preview: str
    nic_intent: str
    nic_agents: list[str]
    predicted_agent: str | None = None
    actual_selected_agent: str | None = None
    nic_tier: str
    actual_model_tier: str | None = None
    nic_search: str
    actual_search_strategy: str | None = None
    nic_confidence: float
    confidence_band: str | None = None
    is_ood: bool | None = None
    predicted_latency_ms: float | None = None
    actual_latency_ms: float | None = None
    predicted_tokens: int | None = None
    actual_tokens: int | None = None
    fallback_status: str | None = None
    legacy_agent: str
    legacy_tier: str
    agreed_agent: bool
    agreed_tier: bool
    agreed_search: bool | None = None
    routing_latency_ms: float
    deployment_mode: str = "shadow"


def record_shadow_comparison(
    record: NICShadowRecord,
    log_path: Path | None = None,
) -> dict:
    """Persist a shadow comparison record without blocking request execution."""
    payload = record.model_dump()
    target = log_path or (Path("logs") / "nic_shadow.jsonl")
    with _LOCK:
        _RECENT_SHADOW.append(payload)
        if len(_RECENT_SHADOW) > _MAX_SHADOW:
            del _RECENT_SHADOW[0 : len(_RECENT_SHADOW) - _MAX_SHADOW]
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")
    return payload


def shadow_summary() -> dict:
    """Return agreement rates and routing latency from recent shadow evaluations."""
    with _LOCK:
        items = list(_RECENT_SHADOW)
    if not items:
        return {"count": 0, "agent_agreement": 0.0, "tier_agreement": 0.0, "avg_routing_ms": 0.0}
    n = len(items)
    return {
        "count": n,
        "agent_agreement": round(sum(1 for r in items if r["agreed_agent"]) / n, 4),
        "tier_agreement": round(sum(1 for r in items if r["agreed_tier"]) / n, 4),
        "avg_routing_ms": round(sum(float(r["routing_latency_ms"]) for r in items) / n, 3),
    }
