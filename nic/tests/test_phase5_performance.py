"""Phase 5 tests: PredictivePerformanceNetwork baseline, telemetry-adjusted, and trained modes."""

import tempfile
from pathlib import Path

from core import telemetry
from nic.performance import PredictivePerformanceNetwork


def main() -> None:
    results: list[tuple[str, bool]] = []
    telemetry.reset()

    with tempfile.TemporaryDirectory() as tmp:
        net = PredictivePerformanceNetwork(artifact_path=Path(tmp) / "perf.joblib")

        # 1. Cold start uses transparent baseline_fallback
        est_base = net.estimate(tier="fast", complexity="low", search_strategy="none", exec_mode="direct")
        results.append(
            (
                "cold estimate reports baseline_fallback",
                est_base.estimation_source == "baseline_fallback"
                and est_base.predicted_search_latency_ms == 0.0
                and 0.5 <= est_base.completion_probability <= 1.0,
            )
        )

        # 2. With live telemetry, uses telemetry_adjusted
        telemetry.record_latency("gemini_api_ms", 420.0)
        telemetry.record_latency("search_ms", 310.0)
        est_tel = net.estimate(tier="balanced", complexity="medium", search_strategy="targeted", exec_mode="single_agent")
        results.append(
            (
                "live telemetry triggers telemetry_adjusted",
                est_tel.estimation_source == "telemetry_adjusted"
                and est_tel.predicted_model_latency_ms == 420.0
                and est_tel.predicted_search_latency_ms == 310.0,
            )
        )

        # 3. Fitting on >= 10 measured records activates trained_model
        synth = [
            {"tier": "fast", "complexity": "low", "needs_search": 0, "needs_memory": 0, "agents": ["research"], "latency_ms": 480.0, "tokens": 180}
            for _ in range(6)
        ] + [
            {"tier": "pro", "complexity": "high", "needs_search": 1, "needs_memory": 1, "agents": ["data", "ml"], "latency_ms": 2800.0, "tokens": 1350}
            for _ in range(6)
        ]
        fit_res = net.fit_from_records(synth)
        est_tr = net.estimate(tier="pro", complexity="high", search_strategy="deep", needs_memory=True, exec_mode="multi_agent")
        results.append(
            (
                "trained_model activates with >=10 measured records",
                fit_res["trained"] is True
                and est_tr.estimation_source == "trained_model"
                and est_tr.predicted_total_latency_ms > est_base.predicted_total_latency_ms,
            )
        )

    telemetry.reset()
    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
