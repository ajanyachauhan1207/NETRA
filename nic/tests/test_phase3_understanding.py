"""Phase 3 tests: SemanticEncoder, LRU cache, feature fusion, and SemanticUnderstandingProbe."""

import tempfile
from pathlib import Path

from nic.encoders import SemanticEncoder, SemanticUnderstandingProbe, train_and_evaluate_understanding
from nic.feedback import build_dataset


def main() -> None:
    results: list[tuple[str, bool]] = []

    enc = SemanticEncoder()
    vecs, meta1 = enc.encode_fused(["write a python function for binary search"])
    _, meta2 = enc.encode_fused(["write a python function for binary search"])
    results.append(("encode_fused produces 395-dim float32 matrix", vecs.shape == (1, 395)))
    results.append(("LRU cache hits on repeat query", meta2["cache_hits"] == 1 and meta2["cache_misses"] == 0))

    with tempfile.TemporaryDirectory() as tmp:
        ds_dir = Path(tmp) / "datasets"
        art_dir = Path(tmp) / "model_artifacts"
        build_dataset(datasets_dir=ds_dir)
        report = train_and_evaluate_understanding(datasets_dir=ds_dir, artifacts_dir=art_dir, encoder=enc)
        results.append(
            (
                "train_and_evaluate_understanding achieves strong test accuracy",
                report["test"]["agent_accuracy"] >= 0.7
                and (art_dir / "semantic_understanding.joblib").is_file()
                and (ds_dir / "evaluation" / "phase3_understanding.json").is_file(),
            )
        )

    # Probe analyze() outputs all understanding fields
    import json
    train_rows = [json.loads(l) for l in Path("datasets/processed/train.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    probe = SemanticUnderstandingProbe(encoder=enc)
    probe.fit(train_rows)
    out = probe.analyze("scan the repo for hardcoded API keys")
    results.append(
        (
            "analyze returns intent, domain, complexity, ambiguity, clarification_needed",
            {"intent", "domain", "complexity", "reasoning_depth", "needs_external_info", "ambiguity", "clarification_needed"} <= set(out),
        )
    )
    results.append(("analyze routes security prompt to security domain", out["domain"] == "security"))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
