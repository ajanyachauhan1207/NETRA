"""Phase 2 tests: dataset ingestion, redaction, leakage-free splits, and LightGBM baseline."""

import tempfile
from pathlib import Path

from nic.feedback import build_dataset, extract_structured_features, redact_text
from nic.models import train_and_evaluate_lightgbm


def main() -> None:
    results: list[tuple[str, bool]] = []

    # 1. Secret & PII redaction
    raw = "scan sk-abc12345678901234567890123 and email alice@example.com from 192.168.1.5"
    red = redact_text(raw)
    results.append(
        (
            "redact_text strips secrets, emails, and IPs",
            "sk-abc" not in red and "alice@example.com" not in red and "192.168.1.5" not in red,
        )
    )

    # 2. Structured feature extraction
    feats = extract_structured_features("inspect churn.csv, train random forest, and deploy docker?")
    results.append(
        (
            "extract_structured_features detects data, ml, deploy, question",
            feats["has_data_ext"] == 1.0
            and feats["has_ml_kw"] == 1.0
            and feats["has_deploy_kw"] == 1.0
            and feats["question_mark"] == 1.0,
        )
    )

    # 3. Leakage-free dataset build + LightGBM baseline in temp dir
    with tempfile.TemporaryDirectory() as tmp:
        ds_dir = Path(tmp) / "datasets"
        art_dir = Path(tmp) / "model_artifacts"
        manifest = build_dataset(datasets_dir=ds_dir)
        results.append(
            (
                "build_dataset creates leakage-free train/val/test splits",
                manifest["leakage_free"] is True
                and manifest["train_count"] > 0
                and manifest["val_count"] > 0
                and manifest["test_count"] > 0
                and (ds_dir / "raw" / "netra_raw.jsonl").is_file()
                and (ds_dir / "processed" / "train.jsonl").is_file(),
            )
        )

        report = train_and_evaluate_lightgbm(datasets_dir=ds_dir, artifacts_dir=art_dir)
        results.append(
            (
                "LightGBM baseline trains, evaluates, and saves artifact",
                report["test_accuracy"] >= 0.5
                and (art_dir / "lightgbm_baseline.joblib").is_file()
                and (ds_dir / "evaluation" / "phase2_baseline.json").is_file(),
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
