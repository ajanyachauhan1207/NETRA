"""Phase 6 Confidence & Uncertainty Engine: temperature scaling, Brier, ECE, reliability & OOD detection."""

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn


def compute_brier_score(probs: np.ndarray, y_true_idx: np.ndarray) -> float:
    """Multiclass Brier score: mean squared error between probability vector and one-hot target."""
    if len(y_true_idx) == 0:
        return 0.0
    n, k = probs.shape
    one_hot = np.zeros((n, k), dtype=np.float64)
    one_hot[np.arange(n), y_true_idx] = 1.0
    return round(float(np.mean(np.sum((probs - one_hot) ** 2, axis=1))), 4)


def reliability_diagram(probs: np.ndarray, y_true_idx: np.ndarray, n_bins: int = 5) -> list[dict[str, Any]]:
    """Compute per-bin confidence, accuracy, and sample count for reliability diagrams."""
    if len(y_true_idx) == 0:
        return []
    preds = np.argmax(probs, axis=1)
    confs = np.max(probs, axis=1)
    correct = (preds == y_true_idx).astype(np.float64)
    bins: list[dict[str, Any]] = []
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        mask = (confs >= lo) & (confs <= hi if b == n_bins - 1 else confs < hi)
        cnt = int(np.sum(mask))
        bins.append(
            {
                "bin": f"{lo:.1f}-{hi:.1f}",
                "count": cnt,
                "avg_confidence": round(float(np.mean(confs[mask])), 4) if cnt else 0.0,
                "avg_accuracy": round(float(np.mean(correct[mask])), 4) if cnt else 0.0,
            }
        )
    return bins


def compute_ece(probs: np.ndarray, y_true_idx: np.ndarray, n_bins: int = 5) -> float:
    """Expected Calibration Error across confidence bins."""
    n = len(y_true_idx)
    if n == 0:
        return 0.0
    bins = reliability_diagram(probs, y_true_idx, n_bins=n_bins)
    ece = sum((b["count"] / n) * abs(b["avg_accuracy"] - b["avg_confidence"]) for b in bins if b["count"] > 0)
    return round(float(ece), 4)


class TemperatureScaler:
    """Post-hoc temperature scaling for logits: calibrated_probs = softmax(logits / T)."""

    def __init__(self, temperature: float = 1.0) -> None:
        self.temperature = max(0.05, float(temperature))

    def fit(self, logits: np.ndarray, y_true_idx: np.ndarray) -> float:
        """Optimize scalar temperature T on validation logits by minimizing NLL."""
        log_t = nn.Parameter(torch.zeros(1, dtype=torch.float32))
        z = torch.tensor(logits, dtype=torch.float32)
        y = torch.tensor(y_true_idx, dtype=torch.long)
        nll = nn.CrossEntropyLoss()
        opt = torch.optim.LBFGS([log_t], lr=0.1, max_iter=60)

        def _closure():
            opt.zero_grad()
            temp = torch.exp(log_t).clamp(min=0.1, max=10.0)
            loss = nll(z / temp, y)
            loss.backward()
            return loss

        opt.step(_closure)
        self.temperature = round(float(torch.exp(log_t).clamp(min=0.1, max=10.0).item()), 4)
        return self.temperature

    def predict_proba(self, logits: np.ndarray) -> np.ndarray:
        scaled = logits / self.temperature
        shifted = scaled - np.max(scaled, axis=-1, keepdims=True)
        exp_z = np.exp(shifted)
        return exp_z / np.sum(exp_z, axis=-1, keepdims=True)


class OODDetector:
    """Detect out-of-distribution inputs using embedding similarity & predictive entropy."""

    def __init__(self, sim_threshold: float = 0.25, entropy_threshold: float = 0.80) -> None:
        self.sim_threshold = sim_threshold
        self.entropy_threshold = entropy_threshold
        self.train_embeddings: np.ndarray | None = None

    def fit(self, embeddings: np.ndarray) -> None:
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True) + 1e-9
        self.train_embeddings = (embeddings / norms).astype(np.float32)

    def max_similarity(self, emb: np.ndarray) -> float:
        if self.train_embeddings is None or len(self.train_embeddings) == 0:
            return 1.0
        v = emb.reshape(-1).astype(np.float32)
        v = v / (float(np.linalg.norm(v)) + 1e-9)
        sims = self.train_embeddings @ v
        return round(float(np.max(sims)), 4)

    def assess(self, emb: np.ndarray, probs: np.ndarray, high_thresh: float = 0.70, med_thresh: float = 0.45) -> dict[str, Any]:
        p = np.clip(probs.reshape(-1).astype(np.float64), 1e-9, 1.0)
        conf = round(float(np.max(p)), 4)
        norm_ent = round(float(-np.sum(p * np.log(p)) / math.log(max(2, len(p)))), 4)
        max_sim = self.max_similarity(emb)
        is_ood = (max_sim < self.sim_threshold) or (norm_ent > self.entropy_threshold)
        band = "low" if is_ood or conf < med_thresh else ("high" if conf >= high_thresh else "medium")
        return {
            "confidence": conf,
            "entropy": norm_ent,
            "max_cosine_sim": max_sim,
            "is_ood": is_ood,
            "band": band,
            "trigger_fallback": band == "low",
        }


def fit_and_evaluate_calibration(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
) -> dict[str, Any]:
    """Fit TemperatureScaler + OODDetector on val split and evaluate on test split."""
    import joblib
    from core.neural_router import CANONICAL_ORDER
    from nic.encoders.semantic_encoder import get_semantic_encoder
    from nic.models.multitask_net import MultiTaskNICNet

    ckpt = torch.load(artifacts_dir / "nic_multitask.pt", map_location="cpu", weights_only=True)
    enc = get_semantic_encoder()
    model = MultiTaskNICNet(in_dim=ckpt["in_dim"], num_intents=len(ckpt["intent_vocab"]))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    def _load(name: str):
        return [json.loads(l) for l in (datasets_dir / "processed" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    train_rows = _load("train")
    val_rows = _load("val")
    test_rows = _load("test")
    agent_idx = {a: i for i, a in enumerate(CANONICAL_ORDER)}

    X_tr_emb, _ = enc.encode_text([r["task"] for r in train_rows])
    X_val, _ = enc.encode_fused([r["task"] for r in val_rows])
    X_te, _ = enc.encode_fused([r["task"] for r in test_rows])

    with torch.no_grad():
        val_logits = model(torch.tensor(X_val, dtype=torch.float32))["agent"].numpy()
        te_logits = model(torch.tensor(X_te, dtype=torch.float32))["agent"].numpy()

    y_val = np.array([agent_idx[r["agent"]] for r in val_rows], dtype=np.int64)
    y_te = np.array([agent_idx[r["agent"]] for r in test_rows], dtype=np.int64)

    raw_scaler = TemperatureScaler(1.0)
    raw_te_probs = raw_scaler.predict_proba(te_logits)

    cal_scaler = TemperatureScaler(1.0)
    temp = cal_scaler.fit(val_logits, y_val)
    cal_te_probs = cal_scaler.predict_proba(te_logits)

    ood = OODDetector()
    ood.fit(X_tr_emb)

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"temperature": temp, "train_embeddings": ood.train_embeddings, "sim_threshold": ood.sim_threshold, "entropy_threshold": ood.entropy_threshold},
        artifacts_dir / "nic_calibration.joblib",
    )

    report = {
        "temperature": temp,
        "raw_test_ece": compute_ece(raw_te_probs, y_te),
        "calibrated_test_ece": compute_ece(cal_te_probs, y_te),
        "raw_test_brier": compute_brier_score(raw_te_probs, y_te),
        "calibrated_test_brier": compute_brier_score(cal_te_probs, y_te),
        "reliability_bins": reliability_diagram(cal_te_probs, y_te),
    }
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "phase6_calibration.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
