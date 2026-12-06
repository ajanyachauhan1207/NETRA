"""Run tracing: one JSON line per agent run, version tracking, and retention."""

import hashlib
import json
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from core.llm import TIERS

LOG_PATH = Path("logs") / "runs.jsonl"
_PROGRESS_CB: ContextVar[Callable[[str, dict], None] | None] = ContextVar(
    "_PROGRESS_CB", default=None
)


@contextmanager
def progress_listener(cb: Callable[[str, dict], None]):
    """Bind a per-job progress callback for the current execution context."""
    token = _PROGRESS_CB.set(cb)
    try:
        yield
    finally:
        _PROGRESS_CB.reset(token)


def emit_progress(kind: str, data: dict) -> None:
    """Emit a live progress event if a listener is active."""
    cb = _PROGRESS_CB.get()
    if cb is not None:
        try:
            cb(kind, data)
        except Exception:
            pass


def prompt_hash(system_prompt: str) -> str:
    """Short stable hash of an agent's system prompt for version tracking."""
    return hashlib.sha256(system_prompt.encode("utf-8")).hexdigest()[:10]


def log_run(
    agent: str,
    task: str,
    result: Any,
    tier: str = "balanced",
    prompt_ver: str = "",
) -> None:
    """Append one record. Never raises, logging must not break agents."""
    try:
        LOG_PATH.parent.mkdir(exist_ok=True)
        record = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "agent": agent,
            "tier": tier,
            "models": TIERS.get(tier, TIERS["balanced"]),
            "prompt_hash": prompt_ver,
            "task": task[:200],
            "seconds": round(result.seconds, 1),
            "steps": len(result.steps),
            "tool_calls": sum(1 for s in result.steps if s.kind == "tool_call"),
            "tool_errors": result.tool_errors,
            "tokens": result.tokens,
            "answer_chars": len(result.answer),
            "stopped_early": result.answer.startswith("Stopped:"),
        }
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except Exception:
        pass


def prune_logs(max_age_days: int = 30) -> dict:
    """Remove log entries older than max_age_days."""
    if not LOG_PATH.is_file():
        return {"kept": 0, "removed": 0}
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    kept, removed = [], 0
    for line in LOG_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            ts = datetime.strptime(rec["time"], "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=timezone.utc
            )
            if ts >= cutoff:
                kept.append(line)
            else:
                removed += 1
        except Exception:
            kept.append(line)
    LOG_PATH.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
    return {"kept": len(kept), "removed": removed}


def summarize() -> None:
    """Print per-agent averages from the log."""
    if not LOG_PATH.exists():
        print("No runs logged yet.")
        return
    lines = LOG_PATH.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines if line.strip()]
    for agent in sorted({r["agent"] for r in rows}):
        rs = [r for r in rows if r["agent"] == agent]
        n = len(rs)
        print(
            f"{agent}: runs={n}"
            f" avg_sec={sum(r['seconds'] for r in rs) / n:.1f}"
            f" avg_calls={sum(r['tool_calls'] for r in rs) / n:.1f}"
            f" avg_tokens={sum(r['tokens'] for r in rs) / n:.0f}"
            f" tool_errors={sum(r['tool_errors'] for r in rs)}"
            f" stopped_early={sum(r['stopped_early'] for r in rs)}"
        )


if __name__ == "__main__":
    summarize()
