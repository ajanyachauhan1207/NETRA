"""NIC 2.0 Phase 1 tests: provenance separation, expanded splits, and data quality report."""

import json
import tempfile
from pathlib import Path

from nic.feedback import build_dataset


def main() -> None:
    results: list[tuple[str, bool]] = []

    with tempfile.TemporaryDirectory() as tmp:
        ds_dir = Path(tmp) / "datasets"
        manifest = build_dataset(datasets_dir=ds_dir)
        qrep = json.loads((ds_dir / "evaluation" / "data_quality_report.json").read_text(encoding="utf-8"))

        results.append(
            (
                "expanded dataset has >= 180 cleaned samples and >= 45 held-out test samples",
                manifest["cleaned_count"] >= 180 and manifest["test_count"] >= 45,
            )
        )
        results.append(("leakage_free is True", manifest["leakage_free"] is True))
        results.append(
            (
                "provenance files separate real_observed and human_labeled",
                (ds_dir / "processed" / "by_provenance" / "real_observed.jsonl").is_file()
                and (ds_dir / "processed" / "by_provenance" / "human_labeled.jsonl").is_file(),
            )
        )
        results.append(
            (
                "human_labeled rows have no fabricated latency/tokens",
                all(
                    json.loads(l).get("latency_ms") is None
                    for l in (ds_dir / "processed" / "by_provenance" / "human_labeled.jsonl").read_text(encoding="utf-8").splitlines()
                    if l.strip()
                ),
            )
        )
        results.append(
            (
                "data_quality_report includes imbalance ratio & missing counts",
                "agent_imbalance_ratio" in qrep and "missing_latency_count" in qrep,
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
