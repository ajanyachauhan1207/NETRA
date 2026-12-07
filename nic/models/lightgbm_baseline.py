"""Phase 2 LightGBM tabular + TF-IDF baseline & comparison against existing MLP router."""

import json
from pathlib import Path
import time
from typing import Any

import numpy as np


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _featurize(rows: list[dict[str, Any]], word_vec=None, char_vec=None, fit: bool = False):
    from scipy.sparse import csr_matrix, hstack
    from sklearn.feature_extraction.text import TfidfVectorizer

    texts = [r["task"] for r in rows]
    feat_keys = sorted(rows[0]["features"].keys()) if rows else []
    num_mat = np.array([[float(r["features"][k]) for k in feat_keys] for r in rows], dtype=np.float32)

    if fit:
        word_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        Xw = word_vec.fit_transform(texts)
        Xc = char_vec.fit_transform(texts)
    else:
        Xw = word_vec.transform(texts)
        Xc = char_vec.transform(texts)

    X = hstack([Xw, Xc, csr_matrix(num_mat)], format="csr")
    return X, word_vec, char_vec, feat_keys


def train_and_evaluate_lightgbm(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
) -> dict[str, Any]:
    """Train LightGBM on processed train split and benchmark on val/test vs existing MLP."""
    import joblib
    from lightgbm import LGBMClassifier
    from sklearn.metrics import accuracy_score, f1_score

    train_rows = _load_jsonl(datasets_dir / "processed" / "train.jsonl")
    val_rows = _load_jsonl(datasets_dir / "processed" / "val.jsonl")
    test_rows = _load_jsonl(datasets_dir / "processed" / "test.jsonl")
    if not train_rows or not test_rows:
        raise RuntimeError("Processed dataset splits not found; run build_dataset() first.")

    X_tr, wv, cv, feat_keys = _featurize(train_rows, fit=True)
    X_val, _, _, _ = _featurize(val_rows, wv, cv, fit=False)
    X_te, _, _, _ = _featurize(test_rows, wv, cv, fit=False)

    y_tr = [r["agent"] for r in train_rows]
    y_val = [r["agent"] for r in val_rows]
    y_te = [r["agent"] for r in test_rows]

    clf = LGBMClassifier(
        n_estimators=120,
        learning_rate=0.08,
        num_leaves=15,
        min_child_samples=3,
        class_weight="balanced",
        random_state=42,
        verbosity=-1,
    )
    t_fit0 = time.perf_counter()
    clf.fit(X_tr, y_tr)
    fit_ms = round((time.perf_counter() - t_fit0) * 1000.0, 2)

    val_pred = clf.predict(X_val)
    t_inf0 = time.perf_counter()
    te_pred = clf.predict(X_te)
    inf_ms_per_sample = round(((time.perf_counter() - t_inf0) * 1000.0) / max(1, len(test_rows)), 4)

    tier_clf = LGBMClassifier(
        n_estimators=100,
        learning_rate=0.08,
        num_leaves=15,
        min_child_samples=3,
        class_weight="balanced",
        random_state=42,
        verbosity=-1,
    )
    tier_clf.fit(X_tr, [r["tier"] for r in train_rows])
    tier_te_acc = round(float(accuracy_score([r["tier"] for r in test_rows], tier_clf.predict(X_te))), 4)

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"agent_clf": clf, "tier_clf": tier_clf, "word_vec": wv, "char_vec": cv, "feat_keys": feat_keys},
        artifacts_dir / "lightgbm_baseline.joblib",
    )

    report = {
        "train_samples": len(train_rows),
        "val_samples": len(val_rows),
        "test_samples": len(test_rows),
        "fit_ms": fit_ms,
        "inference_ms_per_sample": inf_ms_per_sample,
        "val_accuracy": round(float(accuracy_score(y_val, val_pred)), 4),
        "val_macro_f1": round(float(f1_score(y_val, val_pred, average="macro", zero_division=0)), 4),
        "test_accuracy": round(float(accuracy_score(y_te, te_pred)), 4),
        "test_macro_f1": round(float(f1_score(y_te, te_pred, average="macro", zero_division=0)), 4),
        "tier_test_accuracy": tier_te_acc,
    }
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "phase2_baseline.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
