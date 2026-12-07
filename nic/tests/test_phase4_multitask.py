"""Phase 4 tests: PyTorch MultiTaskNICNet, masked loss, training, and inference."""

import tempfile
from pathlib import Path
import torch

from nic.encoders import SemanticEncoder
from nic.feedback import build_dataset
from nic.models.multitask_net import masked_smooth_l1, predict_multitask, train_and_evaluate_multitask


def main() -> None:
    results: list[tuple[str, bool]] = []

    # 1. Masked regression loss produces 0 when all masked out
    p = torch.tensor([1.0, 2.0], requires_grad=True)
    t = torch.tensor([0.0, 0.0])
    m = torch.tensor([0.0, 0.0])
    loss0 = masked_smooth_l1(p, t, m)
    loss0.backward()
    results.append(("masked_smooth_l1 returns 0 and zero grad when masked", float(loss0.item()) == 0.0 and float(p.grad.abs().sum().item()) == 0.0))

    # 2. Train, evaluate, save checkpoint, and run inference
    enc = SemanticEncoder()
    with tempfile.TemporaryDirectory() as tmp:
        ds_dir = Path(tmp) / "datasets"
        art_dir = Path(tmp) / "model_artifacts"
        build_dataset(datasets_dir=ds_dir)
        report = train_and_evaluate_multitask(datasets_dir=ds_dir, artifacts_dir=art_dir, encoder=enc)
        ckpt = art_dir / "nic_multitask.pt"
        results.append(
            (
                "train_and_evaluate_multitask saves checkpoint and achieves >=0.75 test accuracy",
                ckpt.is_file()
                and report["test"]["agent_accuracy"] >= 0.75
                and (ds_dir / "evaluation" / "phase4_multitask.json").is_file(),
            )
        )
        pred = predict_multitask("scan the repository for leaked API keys", ckpt_path=ckpt, encoder=enc)
        results.append(
            (
                "predict_multitask returns all 10 task fields",
                {"intent", "agent", "agents", "model_tier", "search_strategy", "needs_memory", "execution_mode", "complexity", "predicted_latency_ms", "predicted_tokens", "expected_quality"} <= set(pred),
            )
        )
        results.append(("predict_multitask routes security prompt to security", pred["agent"] == "security"))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
