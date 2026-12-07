"""Phase 6 tests: TemperatureScaler, ECE, Brier score, reliability diagram, and OODDetector."""

import numpy as np

from nic.confidence import (
    OODDetector,
    TemperatureScaler,
    compute_brier_score,
    compute_ece,
    fit_and_evaluate_calibration,
    reliability_diagram,
)


def main() -> None:
    results: list[tuple[str, bool]] = []

    # 1. Overconfident logits calibrated by TemperatureScaler
    logits = np.array([[6.0, 0.1, 0.1], [5.5, 0.2, 0.1], [0.1, 5.8, 0.2], [5.0, 4.5, 0.1], [0.1, 0.2, 6.2]], dtype=np.float32)
    y_true = np.array([0, 0, 1, 1, 2], dtype=np.int64)
    raw_probs = TemperatureScaler(1.0).predict_proba(logits)
    scaler = TemperatureScaler()
    temp = scaler.fit(logits, y_true)
    cal_probs = scaler.predict_proba(logits)
    raw_brier = compute_brier_score(raw_probs, y_true)
    cal_brier = compute_brier_score(cal_probs, y_true)
    bins = reliability_diagram(cal_probs, y_true, n_bins=5)
    results.append(("TemperatureScaler adjusts temperature > 1 on overconfident logits", temp > 1.0 and cal_brier <= raw_brier))
    results.append(("reliability_diagram returns 5 bins", len(bins) == 5 and compute_ece(cal_probs, y_true) >= 0.0))

    # 2. OODDetector flags orthogonal embedding
    ood = OODDetector(sim_threshold=0.3)
    in_dist = np.array([[1.0, 0.0, 0.0, 0.0], [0.9, 0.1, 0.0, 0.0]], dtype=np.float32)
    ood.fit(in_dist)
    out_vec = np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float32)
    res_ood = ood.assess(out_vec, np.array([0.85, 0.10, 0.05]))
    res_in = ood.assess(np.array([0.95, 0.05, 0.0, 0.0], dtype=np.float32), np.array([0.90, 0.05, 0.05]))
    results.append(("OODDetector flags orthogonal vector as OOD & triggers fallback", res_ood["is_ood"] is True and res_ood["trigger_fallback"] is True))
    results.append(("OODDetector accepts in-distribution vector as high band", res_in["is_ood"] is False and res_in["band"] == "high"))

    # 3. Fit & evaluate calibration on real MultiTaskNICNet checkpoint
    cal_report = fit_and_evaluate_calibration()
    results.append(
        (
            "fit_and_evaluate_calibration produces nic2_phase4_calibration.json with data-driven OOD threshold",
            "calibrated_test_ece" in cal_report
            and "learned_ood_sim_threshold" in cal_report
            and cal_report["calibrated_test_ece"] <= cal_report["raw_test_ece"],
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
