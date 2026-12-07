"""NIC 2.0 Phase 8 Shadow Validation suite across representative real-world prompts."""

import json
from pathlib import Path
import time

from nic.config import get_nic_config
from nic.decision import NICRequest
from nic.serving.adapter import _DEFAULT_ADAPTER
from nic.telemetry import shadow_summary


def main() -> None:
    cfg = get_nic_config()
    assert cfg.deployment_mode == "shadow", f"Expected shadow mode, got {cfg.deployment_mode}"
    _DEFAULT_ADAPTER._ensure_loaded()

    cases = [
        ("what is photosynthesis?", "research", "fast"),
        ("write a multi-stage Dockerfile for FastAPI", "deploy", "balanced"),
        ("compare LoRA and QLoRA fine-tuning tradeoffs", "research", "pro"),
        ("write a python token bucket rate limiter with tests", "code", "balanced"),
        ("inspect orders.csv for missing values and outliers", "data", "balanced"),
        ("train XGBoost on fraud.csv and report PR-AUC", "ml", "pro"),
        ("extract line items from scanned_receipt.png", "vision", "balanced"),
        ("audit FastAPI endpoints for missing auth dependencies", "security", "pro"),
        ("clean users.csv, build churn classifier, and write Dockerfile", "data", "pro"),
        ("help me with this", "research", "balanced"),
        ("zxqjvplk blorbify quantum waffle 99812", "research", "balanced"),
    ]
    rows = []
    for task, exp_ag, exp_tier in cases:
        t0 = time.perf_counter()
        rec = _DEFAULT_ADAPTER.recommend(NICRequest(task=task))
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        rows.append(
            {
                "task": task,
                "expected_agent": exp_ag,
                "expected_tier": exp_tier,
                "nic_agents": rec.agents,
                "nic_tier": rec.model_tier,
                "nic_search": rec.search_strategy,
                "band": rec.confidence_band,
                "confidence": rec.confidence,
                "is_ood": rec.uncertainty.get("is_ood"),
                "max_cosine_sim": rec.uncertainty.get("max_cosine_sim"),
                "pred_latency_ms": rec.predicted_latency_ms,
                "routing_ms": ms,
            }
        )

    summary = shadow_summary()
    out = {"deployment_mode": cfg.deployment_mode, "shadow_summary": summary, "cases": rows}
    Path("datasets/evaluation/nic2_shadow_validation.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    # Verify core domain prompts (first 8) match expected primary agent
    core_hits = sum(1 for r in rows[:8] if r["expected_agent"] in r["nic_agents"])
    print(f"shadow_summary={summary}")
    print(f"core_domain_hits={core_hits}/8")
    for r in rows:
        print(f"{r['task'][:38]:38s} | agents={r['nic_agents']} tier={r['nic_tier']} band={r['band']}({r['confidence']}) ood={r['is_ood']} ms={r['routing_ms']}")
    if core_hits < 7:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
