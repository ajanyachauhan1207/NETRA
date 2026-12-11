"""Structured routing outcome logger & quality-gated learning store."""

from collections import Counter
import json
from pathlib import Path
import threading
import time

OUTCOMES_PATH = Path("logs") / "routing_outcomes.jsonl"
_LOCK = threading.Lock()
_RECENT: list[dict] = []
_MAX_RECENT = 200


def record_outcome(
    *,
    task: str,
    category: str,
    selected_model: str,
    selected_agent: str,
    strategy: str,
    confidence: float,
    total_latency_ms: float = 0.0,
    ttft_ms: float = 0.0,
    tokens: int | None = None,
    search_ms: float = 0.0,
    agent_ms: float = 0.0,
    retries: int = 0,
    status: str = "completed",
    quality_score: float | None = None,
    feedback: str | None = None,
    request_id: str | None = None,
    predicted_agent: str | None = None,
    predicted_model_tier: str | None = None,
    predicted_search_strategy: str | None = None,
    actual_search_strategy: str | None = None,
    confidence_band: str | None = None,
    is_ood: bool | None = None,
    predicted_latency_ms: float | None = None,
    predicted_tokens: int | None = None,
    fallback_status: str | None = None,
) -> dict:
    """Persist a structured routing outcome for offline validated learning & monitoring."""
    rec = {
        "request_id": request_id,
        "ts": round(time.time(), 3),
        "task": (task or "")[:400],
        "category": category,
        "predicted_agent": predicted_agent,
        "selected_model": selected_model,
        "selected_agent": selected_agent,
        "predicted_model_tier": predicted_model_tier,
        "predicted_search_strategy": predicted_search_strategy,
        "actual_search_strategy": actual_search_strategy,
        "strategy": strategy,
        "confidence": round(float(confidence), 4),
        "confidence_band": confidence_band,
        "is_ood": is_ood,
        "predicted_latency_ms": predicted_latency_ms,
        "total_latency_ms": round(float(total_latency_ms), 2),
        "ttft_ms": round(float(ttft_ms), 2),
        "predicted_tokens": predicted_tokens,
        "tokens": int(tokens) if tokens is not None else None,
        "search_ms": round(float(search_ms), 2),
        "agent_ms": round(float(agent_ms), 2),
        "retries": int(retries),
        "status": status,
        "fallback_status": fallback_status,
        "quality_score": quality_score,
        "feedback": feedback,
    }
    with _LOCK:
        _RECENT.append(rec)
        if len(_RECENT) > _MAX_RECENT:
            del _RECENT[0 : len(_RECENT) - _MAX_RECENT]
        OUTCOMES_PATH.parent.mkdir(exist_ok=True)
        with OUTCOMES_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
    return rec


def record_feedback(task_prefix: str, quality_score: float, feedback: str = "") -> bool:
    """Attach user feedback/quality score to the most recent matching outcome."""
    pref = (task_prefix or "").strip().lower()
    if not pref:
        return False
    with _LOCK:
        for rec in reversed(_RECENT):
            if rec["task"].lower().startswith(pref):
                rec["quality_score"] = float(quality_score)
                rec["feedback"] = feedback
                OUTCOMES_PATH.parent.mkdir(exist_ok=True)
                with OUTCOMES_PATH.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")
                return True
    return False


def load_validated_samples(valid_agents: set[str], max_samples: int = 200) -> list[tuple[str, str]]:
    """Extract only completed, zero-retry, quality-checked (task, agent) pairs."""
    if not OUTCOMES_PATH.is_file():
        return []
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in OUTCOMES_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        agent = rec.get("selected_agent")
        task = str(rec.get("task") or "").strip()
        q_score = rec.get("quality_score")
        # Never treat fast failed/low-quality runs as positive training signal
        if (
            agent in valid_agents
            and len(task) >= 8
            and rec.get("status") == "completed"
            and int(rec.get("retries") or 0) == 0
            and (q_score is None or float(q_score) >= 0.7)
        ):
            key = task.lower()
            if key not in seen:
                seen.add(key)
                out.append((task, agent))
    return out[-max_samples:]


def outcome_summary() -> dict:
    """Aggregate recent routing outcomes for the monitoring dashboard."""
    with _LOCK:
        items = list(_RECENT)
    if not items and OUTCOMES_PATH.is_file():
        for line in OUTCOMES_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()[-100:]:
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    if not items:
        return {
            "count": 0,
            "avg_latency_ms": 0.0,
            "success_rate": 0.0,
            "quality_avg": None,
            "by_model": {},
            "by_agent": {},
        }
    ok = sum(1 for r in items if r.get("status") == "completed")
    lats = [float(r.get("total_latency_ms") or 0.0) for r in items]
    quals = [float(r["quality_score"]) for r in items if r.get("quality_score") is not None]
    return {
        "count": len(items),
        "avg_latency_ms": round(sum(lats) / len(lats), 2),
        "success_rate": round(ok / len(items), 4),
        "quality_avg": round(sum(quals) / len(quals), 4) if quals else None,
        "by_model": dict(Counter(str(r.get("selected_model") or "unknown") for r in items)),
        "by_agent": dict(Counter(str(r.get("selected_agent") or "unknown") for r in items)),
    }
