"""NIC 2.0 Phase 7 Benchmark Maturation: 5-way comparison, bootstrap 95% CIs, OOD & latency metrics."""

import json
from pathlib import Path
import time
from typing import Any

import joblib
import numpy as np
import torch
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline

from core.neural_router import CANONICAL_ORDER, _make_features
from core.orchestrator import _keyword_route
from nic.confidence.calibration import OODDetector, compute_brier_score, compute_ece
from nic.encoders.semantic_encoder import get_semantic_encoder
from nic.models.lightgbm_baseline import _featurize
from nic.models.multitask_net import (
    SEARCH_MODES,
    TIERS,
    MultiTaskNICNet,
    _derive_search_mode,
    train_and_evaluate_multitask,
)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _bootstrap_ci(y_true: list[str], y_pred: list[str], n_boot: int = 1000, seed: int = 42) -> dict[str, list[float]]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    if n == 0:
        return {"accuracy_ci95": [0.0, 0.0], "macro_f1_ci95": [0.0, 0.0]}
    yt = np.array(y_true)
    yp = np.array(y_pred)
    accs, f1s = [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yb, pb = yt[idx], yp[idx]
        accs.append(float(np.mean(yb == pb)))
        _, _, f1, _ = precision_recall_fscore_support(yb, pb, average="macro", zero_division=0)
        f1s.append(float(f1))
    return {
        "accuracy_ci95": [round(float(np.percentile(accs, 2.5)), 4), round(float(np.percentile(accs, 97.5)), 4)],
        "macro_f1_ci95": [round(float(np.percentile(f1s, 2.5)), 4), round(float(np.percentile(f1s, 97.5)), 4)],
    }


def _cls_metrics(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    acc = round(float(accuracy_score(y_true, y_pred)), 4)
    p, r, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    ci = _bootstrap_ci(y_true, y_pred)
    return {
        "accuracy": acc,
        "macro_precision": round(float(p), 4),
        "macro_recall": round(float(r), 4),
        "macro_f1": round(float(f1), 4),
        **ci,
    }


def run_benchmark(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
) -> dict[str, Any]:
    """Run leakage-free side-by-side comparison on the held-out test split."""
    train_rows = _load_jsonl(datasets_dir / "processed" / "train.jsonl")
    test_rows = _load_jsonl(datasets_dir / "processed" / "test.jsonl")
    texts_tr = [r["task"] for r in train_rows]
    y_tr = [r["agent"] for r in train_rows]
    texts_te = [r["task"] for r in test_rows]
    y_te = [r["agent"] for r in test_rows]
    agent_idx = {a: i for i, a in enumerate(CANONICAL_ORDER)}
    y_te_idx = np.array([agent_idx[a] for a in y_te], dtype=np.int64)

    # 1. Keyword fallback
    t0 = time.perf_counter()
    kw_preds = [_keyword_route(t.lower()) for t in texts_te]
    kw_ms = round(((time.perf_counter() - t0) * 1000.0) / max(1, len(texts_te)), 4)

    # 2. Legacy TF-IDF MLP (fit strictly on train_rows)
    mlp_pipe = Pipeline(
        [
            ("features", _make_features()),
            ("mlp", MLPClassifier(hidden_layer_sizes=(64,), alpha=0.5, max_iter=1000, tol=1e-3, random_state=42)),
        ]
    )
    mlp_pipe.fit(texts_tr, y_tr)
    t1 = time.perf_counter()
    mlp_probs = mlp_pipe.predict_proba(texts_te)
    mlp_ms = round(((time.perf_counter() - t1) * 1000.0) / max(1, len(texts_te)), 4)
    mlp_classes = list(mlp_pipe.classes_)
    mlp_preds = [mlp_classes[int(i)] for i in np.argmax(mlp_probs, axis=1)]
    mlp_cls_idx = np.array([mlp_classes.index(a) for a in y_te], dtype=np.int64)

    # 3. LightGBM baseline
    lgb_bundle = joblib.load(artifacts_dir / "lightgbm_baseline.joblib")
    X_lgb, _, _, _ = _featurize(test_rows, lgb_bundle["word_vec"], lgb_bundle["char_vec"], fit=False)
    t2 = time.perf_counter()
    lgb_preds = list(lgb_bundle["agent_clf"].predict(X_lgb))
    lgb_ms = round(((time.perf_counter() - t2) * 1000.0) / max(1, len(texts_te)), 4)
    lgb_tier_preds = list(lgb_bundle["tier_clf"].predict(X_lgb))

    # 4. NIC 1.0 Unweighted PyTorch baseline (no checkpoint overwrite)
    enc = get_semantic_encoder()
    v1_rep = train_and_evaluate_multitask(
        datasets_dir=datasets_dir,
        artifacts_dir=artifacts_dir,
        encoder=enc,
        loss_mode="unweighted",
        save_checkpoint=False,
    )

    # 5. NIC 2.0 Improved PyTorch Multi-Task (loaded from nic_multitask.pt)
    ckpt = torch.load(artifacts_dir / "nic_multitask.pt", map_location="cpu", weights_only=True)
    model = MultiTaskNICNet(in_dim=ckpt["in_dim"], num_intents=len(ckpt["intent_vocab"]))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    X_nic, enc_meta = enc.encode_fused(texts_te)
    t3 = time.perf_counter()
    with torch.no_grad():
        out = model(torch.tensor(X_nic, dtype=torch.float32))
    nic_ms = round(((time.perf_counter() - t3) * 1000.0) / max(1, len(texts_te)), 4)
    nic_probs = torch.softmax(out["agent"], dim=-1).numpy()
    nic_preds = [CANONICAL_ORDER[int(i)] for i in np.argmax(nic_probs, axis=1)]
    nic_tier_preds = [TIERS[int(i)] for i in out["tier"].argmax(dim=-1).numpy()]
    nic_srch_preds = [SEARCH_MODES[int(i)] for i in out["search"].argmax(dim=-1).numpy()]

    # OOD evaluation on unfamiliar vs in-distribution prompts
    cal_path = artifacts_dir / "nic_calibration.joblib"
    ood_eval = {}
    if cal_path.is_file():
        cal = joblib.load(cal_path)
        ood = OODDetector(sim_threshold=float(cal["sim_threshold"]), entropy_threshold=float(cal["entropy_threshold"]))
        ood.train_embeddings = cal["train_embeddings"]
        ood_prompts = ["zxqjvplk blorbify quantum waffle 99812", "lorem ipsum dolor sit amet consectetur", "xkcd 404 banana nebula"]
        X_ood, _ = enc.encode_fused(ood_prompts)
        with torch.no_grad():
            ood_logits = model(torch.tensor(X_ood, dtype=torch.float32))["agent"]
        ood_probs = torch.softmax(ood_logits, dim=-1).numpy()
        ood_flags = [
            ood.assess(X_ood[i, : enc.embedding_dim], ood_probs[i])["is_ood"]
            for i in range(len(ood_prompts))
        ]
        in_flags = [
            ood.assess(X_nic[i, : enc.embedding_dim], nic_probs[i])["is_ood"]
            for i in range(len(test_rows))
        ]
        ood_eval = {
            "ood_detection_rate": round(sum(ood_flags) / len(ood_flags), 4),
            "in_dist_false_ood_rate": round(sum(in_flags) / max(1, len(in_flags)), 4),
            "sim_threshold": float(cal["sim_threshold"]),
        }

    bandit_path = datasets_dir / "evaluation" / "phase7_bandit.json"
    bandit_rep = json.loads(bandit_path.read_text(encoding="utf-8")) if bandit_path.is_file() else {}
    perf_path = datasets_dir / "evaluation" / "nic2_phase3_perf.json"
    perf_rep = json.loads(perf_path.read_text(encoding="utf-8")) if perf_path.is_file() else {}

    report = {
        "methodology": {
            "train_samples": len(train_rows),
            "test_samples": len(test_rows),
            "leakage_free": True,
            "bootstrap_resamples": 1000,
        },
        "test_samples": len(test_rows),
        "keyword_fallback": {**_cls_metrics(y_te, kw_preds), "ms_per_sample": kw_ms},
        "legacy_tfidf_mlp": {
            **_cls_metrics(y_te, mlp_preds),
            "ece": compute_ece(mlp_probs, mlp_cls_idx),
            "brier": compute_brier_score(mlp_probs, mlp_cls_idx),
            "ms_per_sample": mlp_ms,
        },
        "lightgbm_baseline": {
            **_cls_metrics(y_te, lgb_preds),
            "tier_accuracy": round(float(accuracy_score([r["tier"] for r in test_rows], lgb_tier_preds)), 4),
            "ms_per_sample": lgb_ms,
        },
        "nic_v1_unweighted": v1_rep["test"],
        "nic_pytorch_multitask": {
            **_cls_metrics(y_te, nic_preds),
            "loss_mode": ckpt.get("loss_mode", "weighted_ce"),
            "tier_accuracy": round(float(accuracy_score([r["tier"] for r in test_rows], nic_tier_preds)), 4),
            "search_accuracy": round(float(accuracy_score([_derive_search_mode(r) for r in test_rows], nic_srch_preds)), 4),
            "ece": compute_ece(nic_probs, y_te_idx),
            "brier": compute_brier_score(nic_probs, y_te_idx),
            "forward_ms_per_sample": nic_ms,
            "encode_ms_total": enc_meta["encode_ms"],
        },
        "ood_evaluation": ood_eval,
        "performance_prediction_cv": perf_rep,
        "constrained_linucb": bandit_rep,
    }
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "phase9_benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (eval_dir / "nic2_phase7_benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
