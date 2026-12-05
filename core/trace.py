"""Run tracing: one JSON line per agent run, plus a summary."""

import json
import time
from pathlib import Path
from typing import Any

LOG_PATH = Path("logs") / "runs.jsonl"


def log_run(agent: str, task: str, result: Any) -> None:
    """Append one record. Never raises, logging must not break agents."""
    try:
        LOG_PATH.parent.mkdir(exist_ok=True)
        record = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "agent": agent,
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
