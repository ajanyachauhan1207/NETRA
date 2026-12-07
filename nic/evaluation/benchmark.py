"""Phase 9 Reproducible Benchmark: Keyword vs Legacy MLP vs LightGBM vs PyTorch NIC vs Bandit."""

import json
from pathlib import Path
import time
from typing import Any

import joblib
import numpy as np
import torch
from sklearn.metrics import accuracy_score, f1_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline

from core.neural_router import CANONICAL_ORDER, _make_features
from core.orchestrator import _keyword_route
from nic.confidence.calibration import compute_brier_score, compute_ece
from nic.encoders.semantic_encoder import get_semantic_encoder
from nic.models.lightgbm_baseline import _featurize
from nic.models.multitask_net import TIERS, MultiTaskNICNet, _derive_search_mode, SEARCH_MODES


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def run_benchmark(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
) -> dict[str, Any]:
    """Run leakage-free side-by-side comparison across all 5 routing strategies."""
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

    # 2. Legacy TF-IDF MLP (fit strictly on train_rows to prevent leakage)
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

    # 4. PyTorch Multi-Task NIC (MiniLM + structured features)
    ckpt = torch.load(artifacts_dir / "nic_multitask.pt", map_location="cpu", weights_only=True)
    enc = get_semantic_encoder()
    model = MultiTaskNICNet(in_dim=ckpt["in_dim"], num_intents=len(ckpt["intent_vocab"]))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    X_nic, _ = enc.encode_fused(texts_te)
    t3 = time.perf_counter()
    with torch.no_grad():
        out = model(torch.tensor(X_nic, dtype=torch.float32))
    nic_ms = round(((time.perf_counter() - t3) * 1000.0) / max(1, len(texts_te)), 4)
    nic_probs = torch.softmax(out["agent"], dim=-1).numpy()
    nic_preds = [CANONICAL_ORDER[int(i)] for i in np.argmax(nic_probs, axis=1)]
    nic_tier_preds = [TIERS[int(i)] for i in out["tier"].argmax(dim=-1).numpy()]
    nic_srch_preds = [SEARCH_MODES[int(i)] for i in out["search"].argmax(dim=-1).numpy()]

    # 5. Constrained LinUCB Bandit (from Phase 7 offline eval)
    bandit_path = datasets_dir / "evaluation" / "phase7_bandit.json"
    bandit_rep = json.loads(bandit_path.read_text(encoding="utf-8")) if bandit_path.is_file() else {}

    report = {
        "test_samples": len(test_rows),
        "keyword_fallback": {
            "accuracy": round(float(accuracy_score(y_te, kw_preds)), 4),
            "macro_f1": round(float(f1_score(y_te, kw_preds, average="macro", zero_division=0)), 4),
            "ms_per_sample": kw_ms,
        },
        "legacy_tfidf_mlp": {
            "accuracy": round(float(accuracy_score(y_te, mlp_preds)), 4),
            "macro_f1": round(float(f1_score(y_te, mlp_preds, average="macro", zero_division=0)), 4),
            "ece": compute_ece(mlp_probs, mlp_cls_idx),
            "brier": compute_brier_score(mlp_probs, mlp_cls_idx),
            "ms_per_sample": mlp_ms,
        },
        "lightgbm_baseline": {
            "accuracy": round(float(accuracy_score(y_te, lgb_preds)), 4),
            "macro_f1": round(float(f1_score(y_te, lgb_preds, average="macro", zero_division=0)), 4),
            "tier_accuracy": round(float(accuracy_score([r["tier"] for r in test_rows], lgb_tier_preds)), 4),
            "ms_per_sample": lgb_ms,
        },
        "nic_pytorch_multitask": {
            "accuracy": round(float(accuracy_score(y_te, nic_preds)), 4),
            "macro_f1": round(float(f1_score(y_te, nic_preds, average="macro", zero_division=0)), 4),
            "tier_accuracy": round(float(accuracy_score([r["tier"] for r in test_rows], nic_tier_preds)), 4),
            "search_accuracy": round(float(accuracy_score([_derive_search_mode(r) for r in test_rows], nic_srch_preds)), 4),
            "ece": compute_ece(nic_probs, y_te_idx),
            "brier": compute_brier_score(nic_probs, y_te_idx),
            "forward_ms_per_sample": nic_ms,
        },
        "constrained_linucb": bandit_rep,
    }
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "phase9_benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
