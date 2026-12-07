"""Phase 7 tests: ConstrainedLinUCB hard constraints, reward function, and offline evaluation."""

import tempfile
from pathlib import Path

from nic.bandits import ConstrainedLinUCB, allowed_arms, compute_reward, evaluate_offline_bandit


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

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
