"""Phase 2 Dataset Pipeline: ingestion, secret/PII redaction, feature extraction, and leakage-free splits."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from core.neural_router import (
    SEED_SAMPLES,
    WORKFLOW_SEEDS,
    _VALID_AGENTS,
    _is_sensitive,
    _target_complexity,
    _target_intent,
    _target_memory,
    _target_search,
    _target_tier,
)
from core.sec_tools import SECRET_PATTERNS

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def redact_text(text: str) -> str:
    """Redact API keys, tokens, emails, and IPv4 addresses before dataset persistence."""
    out = str(text or "")
    for pat in SECRET_PATTERNS.values():
        out = re.sub(pat, "[REDACTED_SECRET]", out)
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", out)
    out = _IPV4_RE.sub("[REDACTED_IP]", out)
    return " ".join(out.split())


def extract_structured_features(task: str) -> dict[str, float]:
    """Extract deterministic tabular features from a task string."""
    low = (task or "").lower()
    words = re.findall(r"\w+", low)
    return {
        "char_len": float(len(task)),
        "word_count": float(len(words)),
        "question_mark": 1.0 if "?" in task else 0.0,
        "multi_clause": float(low.count(" and ") + low.count(" then ") + low.count(",")),
        "has_code_ext": 1.0 if any(ext in low for ext in (".py", ".ts", ".js", ".tsx", "function", "script", "refactor", "debug")) else 0.0,
        "has_data_ext": 1.0 if any(ext in low for ext in (".csv", "dataset", "outlier", "missing", "eda", "correlat")) else 0.0,
        "has_image_ext": 1.0 if any(ext in low for ext in (".png", ".jpg", ".jpeg", ".pdf", "screenshot", "ocr", "chart", "diagram")) else 0.0,
        "has_ml_kw": 1.0 if any(k in low for k in ("train", "model", "random forest", "regression", "classif", "cross validation", "f1", "roc")) else 0.0,
        "has_deploy_kw": 1.0 if any(k in low for k in ("docker", "deploy", "ci/cd", "uvicorn", "container", "health", "rollback")) else 0.0,
        "has_security_kw": 1.0 if any(k in low for k in ("security", "secret", "audit", "vulnerab", "sql injection", "api key", "token")) else 0.0,
        "has_search_kw": 1.0 if any(k in low for k in ("search", "compare", "papers", "recent", "latest", "who invented", "explain", "what is")) else 0.0,
    }


def _collect_raw_records(
    runs_path: Path = Path("logs") / "runs.jsonl",
    outcomes_path: Path = Path("logs") / "routing_outcomes.jsonl",
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []

    for text, agent in SEED_SAMPLES:
        agents = [agent]
        records.append({
            "task": redact_text(text),
            "agent": agent,
            "agents": agents,
            "intent": _target_intent(text, agents),
            "tier": _target_tier(text, agents),
            "needs_search": _target_search(text, agents),
            "needs_memory": _target_memory(text, agents),
            "complexity": _target_complexity(text, agents),
            "sensitive": _is_sensitive(text, agents),
            "source": "seed",
            "latency_ms": None,
            "tokens": None,
            "status": "completed",
        })

    for text, agents in WORKFLOW_SEEDS:
        records.append({
            "task": redact_text(text),
            "agent": agents[0],
            "agents": list(agents),
            "intent": _target_intent(text, agents),
            "tier": _target_tier(text, agents),
            "needs_search": _target_search(text, agents),
            "needs_memory": _target_memory(text, agents),
            "complexity": _target_complexity(text, agents),
            "sensitive": _is_sensitive(text, agents),
            "source": "workflow_seed",
            "latency_ms": None,
            "tokens": None,
            "status": "completed",
        })

    if runs_path.is_file():
        for line in runs_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            agent = rec.get("agent")
            task = redact_text(str(rec.get("task") or ""))
            ans = str(rec.get("answer") or "")
            if (
                agent in _VALID_AGENTS
                and len(task) >= 6
                and int(rec.get("tool_errors") or 0) == 0
                and not ans.startswith(("Stopped:", "Approval required"))
            ):
                agents = [agent]
                records.append({
                    "task": task,
                    "agent": agent,
                    "agents": agents,
                    "intent": _target_intent(task, agents),
                    "tier": _target_tier(task, agents),
                    "needs_search": _target_search(task, agents),
                    "needs_memory": _target_memory(task, agents),
                    "complexity": _target_complexity(task, agents),
                    "sensitive": _is_sensitive(task, agents),
                    "source": "runs_log",
                    "latency_ms": round(float(rec.get("seconds") or 0.0) * 1000.0, 2) if rec.get("seconds") else None,
                    "tokens": int(rec.get("tokens") or 0) if rec.get("tokens") else None,
                    "status": "completed",
                })

    if outcomes_path.is_file():
        for line in outcomes_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            agent = rec.get("selected_agent")
            task = redact_text(str(rec.get("task") or ""))
            q = rec.get("quality_score")
            if (
                agent in _VALID_AGENTS
                and len(task) >= 6
                and rec.get("status") == "completed"
                and int(rec.get("retries") or 0) == 0
                and (q is None or float(q) >= 0.7)
            ):
                agents = [agent]
                records.append({
                    "task": task,
                    "agent": agent,
                    "agents": agents,
                    "intent": rec.get("category") or _target_intent(task, agents),
                    "tier": rec.get("selected_model") or _target_tier(task, agents),
                    "needs_search": _target_search(task, agents),
                    "needs_memory": _target_memory(task, agents),
                    "complexity": _target_complexity(task, agents),
                    "sensitive": _is_sensitive(task, agents),
                    "source": "routing_outcome",
                    "latency_ms": rec.get("total_latency_ms"),
                    "tokens": rec.get("tokens"),
                    "status": "completed",
                })

    return records


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def build_dataset(
    datasets_dir: Path = Path("datasets"),
    runs_path: Path = Path("logs") / "runs.jsonl",
    outcomes_path: Path = Path("logs") / "routing_outcomes.jsonl",
    seed: int = 42,
) -> dict[str, Any]:
    """Ingest, redact, deduplicate, extract features, and create leakage-free train/val/test splits."""
    from sklearn.model_selection import train_test_split

    raw_rows = _collect_raw_records(runs_path=runs_path, outcomes_path=outcomes_path)
    _write_jsonl(datasets_dir / "raw" / "netra_raw.jsonl", raw_rows)

    seen: set[str] = set()
    cleaned: list[dict[str, Any]] = []
    for row in raw_rows:
        t = row["task"]
        if len(t) < 6 or row["agent"] not in _VALID_AGENTS:
            continue
        norm = t.lower()
        if norm in seen:
            continue
        seen.add(norm)
        row["task_hash"] = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
        row["features"] = extract_structured_features(t)
        cleaned.append(row)

    labels = [r["agent"] for r in cleaned]
    train_rows, temp_rows = train_test_split(
        cleaned, test_size=0.30, random_state=seed, stratify=labels
    )
    temp_labels = [r["agent"] for r in temp_rows]
    # Stratified val/test split when every class has >= 2 items in temp_rows
    can_strat_temp = all(c >= 2 for c in Counter(temp_labels).values())
    val_rows, test_rows = train_test_split(
        temp_rows,
        test_size=0.50,
        random_state=seed,
        stratify=temp_labels if can_strat_temp else None,
    )

    _write_jsonl(datasets_dir / "processed" / "train.jsonl", train_rows)
    _write_jsonl(datasets_dir / "processed" / "val.jsonl", val_rows)
    _write_jsonl(datasets_dir / "processed" / "test.jsonl", test_rows)

    manifest = {
        "raw_count": len(raw_rows),
        "cleaned_count": len(cleaned),
        "train_count": len(train_rows),
        "val_count": len(val_rows),
        "test_count": len(test_rows),
        "agent_distribution": dict(Counter(labels)),
        "sources": dict(Counter(r["source"] for r in cleaned)),
        "leakage_free": len(
            {r["task_hash"] for r in train_rows} & {r["task_hash"] for r in val_rows + test_rows}
        ) == 0,
    }
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "split_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
