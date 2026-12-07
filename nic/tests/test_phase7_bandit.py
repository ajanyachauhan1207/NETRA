"""Phase 7 tests: ConstrainedLinUCB hard constraints, reward function, and offline evaluation."""

import tempfile
from pathlib import Path

from nic.bandits import (
    ConstrainedLinUCB,
    allowed_arms,
    compute_reward,
    evaluate_offline_bandit,
    learn_from_validated_outcomes,
    rollback_policy,
    save_policy_version,
)


def main() -> None:
    results: list[tuple[str, bool]] = []

    # 1. Hard constraints
    high_arms = allowed_arms(complexity="high", requires_search=True)
    results.append(
        (
            "hard constraints forbid fast tier on high complexity & none on search",
            all(t != "fast" and s != "none" for t, s in high_arms),
        )
    )

    # 2. Reward penalizes failure & high latency
    r_good = compute_reward(quality=0.95, latency_ms=500.0, tokens=200, failed=False)
    r_fail = compute_reward(quality=0.95, latency_ms=500.0, tokens=200, failed=True)
    results.append(("compute_reward penalizes failure", r_good > r_fail))

    # 3. Offline evaluation converges above static baseline
    with tempfile.TemporaryDirectory() as tmp:
        rep = evaluate_offline_bandit(datasets_dir=Path(tmp) / "ds", artifacts_dir=Path(tmp) / "art", episodes=350)
        results.append(
            (
                "ConstrainedLinUCB beats static balanced/targeted baseline offline",
                rep["linucb_last50_avg_reward"] >= rep["static_balanced_avg_reward"],
            )
        )

    # 4. Validated-only outcome ingestion + policy versioning & rollback
    import json
    with tempfile.TemporaryDirectory() as tmp:
        art = Path(tmp) / "art"
        out_file = Path(tmp) / "outcomes.jsonl"
        b0 = ConstrainedLinUCB()
        v1 = save_policy_version(b0, artifacts_dir=art, note="init")
        out_file.write_text(
            json.dumps({"task": "good run", "selected_model": "fast", "status": "completed", "retries": 0, "quality_score": 0.9, "total_latency_ms": 400, "tokens": 150}) + "\n"
            + json.dumps({"task": "failed run", "selected_model": "fast", "status": "failed", "retries": 2, "quality_score": 0.2}) + "\n"
            + json.dumps({"task": "low quality", "selected_model": "balanced", "status": "completed", "retries": 0, "quality_score": 0.3}) + "\n",
            encoding="utf-8",
        )
        res_learn = learn_from_validated_outcomes(outcomes_path=out_file, artifacts_dir=art)
        rb = rollback_policy(v1["version"], artifacts_dir=art)
        results.append(
            (
                "learn_from_validated_outcomes updates only verified runs & rollback restores v1",
                res_learn["updated"] == 1
                and res_learn["rejected"] == 2
                and rb["rolled_back_to"] == v1["version"],
            )
        )

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
