"""Phase 9 tests: reproducible 5-way benchmark verification."""

from pathlib import Path

from nic.evaluation import run_benchmark


def main() -> None:
    results: list[tuple[str, bool]] = []
    rep = run_benchmark()
    results.append(
        (
            "run_benchmark produces all 5 model comparisons",
            {"keyword_fallback", "legacy_tfidf_mlp", "lightgbm_baseline", "nic_pytorch_multitask", "constrained_linucb"} <= set(rep),
        )
    )
    results.append(
        (
            "PyTorch NIC beats keyword & LightGBM on held-out test split",
            rep["nic_pytorch_multitask"]["accuracy"] > rep["keyword_fallback"]["accuracy"]
            and rep["nic_pytorch_multitask"]["accuracy"] > rep["lightgbm_baseline"]["accuracy"],
        )
    )
    results.append(
        (
            "phase9_benchmark.json written",
            Path("datasets/evaluation/phase9_benchmark.json").is_file(),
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
