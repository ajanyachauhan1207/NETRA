"""Phase 3 Neural Understanding Subsystem: intent, domain, complexity, ambiguity & external-info prediction."""

import json
import math
from pathlib import Path
import time
from typing import Any

import numpy as np

from nic.encoders.semantic_encoder import SemanticEncoder, get_semantic_encoder


def _normalized_entropy(probs: np.ndarray) -> float:
    p = np.clip(probs.astype(np.float64), 1e-9, 1.0)
    ent = -float(np.sum(p * np.log(p)))
    max_ent = math.log(max(2, len(p)))
    return round(min(1.0, max(0.0, ent / max_ent)), 4)


class SemanticUnderstandingProbe:
    """Semantic understanding model built on MiniLM + structured features."""

    def __init__(self, encoder: SemanticEncoder | None = None) -> None:
        self.encoder = encoder or get_semantic_encoder()
        self.agent_clf = None
        self.intent_clf = None
        self.complexity_clf = None
        self.search_clf = None

    def fit(self, train_rows: list[dict[str, Any]]) -> dict[str, Any]:
        from sklearn.linear_model import LogisticRegression

        texts = [r["task"] for r in train_rows]
        X, meta = self.encoder.encode_fused(texts)

        self.agent_clf = LogisticRegression(max_iter=1000, C=2.0, class_weight="balanced", random_state=42)
        self.agent_clf.fit(X, [r["agent"] for r in train_rows])

        self.intent_clf = LogisticRegression(max_iter=1000, C=2.0, class_weight="balanced", random_state=42)
        self.intent_clf.fit(X, [r["intent"] for r in train_rows])

        self.complexity_clf = LogisticRegression(max_iter=1000, C=1.5, class_weight="balanced", random_state=42)
        self.complexity_clf.fit(X, [r["complexity"] for r in train_rows])

        self.search_clf = LogisticRegression(max_iter=1000, C=1.5, class_weight="balanced", random_state=42)
        self.search_clf.fit(X, [int(r["needs_search"]) for r in train_rows])

        return {"backend": meta["backend"], "train_samples": len(train_rows), "fused_dim": int(X.shape[1])}

    def analyze(self, task: str) -> dict[str, Any]:
        """Predict semantic understanding fields for a single task."""
        if self.agent_clf is None:
            raise RuntimeError("SemanticUnderstandingProbe must be fitted or loaded before analyze().")
        X, meta = self.encoder.encode_fused([task])
        a_probs = self.agent_clf.predict_proba(X)[0]
        a_idx = int(np.argmax(a_probs))
        domain = str(self.agent_clf.classes_[a_idx])
        conf = round(float(a_probs[a_idx]), 4)
        ambiguity = _normalized_entropy(a_probs)

        i_probs = self.intent_clf.predict_proba(X)[0]
        intent = str(self.intent_clf.classes_[int(np.argmax(i_probs))])

        c_probs = self.complexity_clf.predict_proba(X)[0]
        complexity = str(self.complexity_clf.classes_[int(np.argmax(c_probs))])

        s_probs = self.search_clf.predict_proba(X)[0]
        s_idx = list(self.search_clf.classes_).index(1) if 1 in self.search_clf.classes_ else 0
        search_prob = round(float(s_probs[s_idx]), 4)
        needs_external = search_prob >= 0.5

        reasoning_depth = "deep" if complexity == "high" else ("shallow" if complexity == "low" else "moderate")
        words = len((task or "").split())
        clarification_needed = (ambiguity >= 0.80 and words <= 3) or words == 0

        return {
            "intent": intent,
            "domain": domain,
            "complexity": complexity,
            "reasoning_depth": reasoning_depth,
            "needs_external_info": needs_external,
            "search_prob": search_prob,
            "ambiguity": ambiguity,
            "clarification_needed": clarification_needed,
            "confidence": conf,
            "backend": meta["backend"],
            "encode_ms": meta["encode_ms"],
        }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def train_and_evaluate_understanding(
    datasets_dir: Path = Path("datasets"),
    artifacts_dir: Path = Path("model_artifacts"),
    encoder: SemanticEncoder | None = None,
) -> dict[str, Any]:
    """Train SemanticUnderstandingProbe on train split and evaluate on val/test."""
    import joblib
    from sklearn.metrics import accuracy_score, f1_score

    train_rows = _load_jsonl(datasets_dir / "processed" / "train.jsonl")
    val_rows = _load_jsonl(datasets_dir / "processed" / "val.jsonl")
    test_rows = _load_jsonl(datasets_dir / "processed" / "test.jsonl")

    probe = SemanticUnderstandingProbe(encoder=encoder)
    fit_info = probe.fit(train_rows)

    def _eval(rows: list[dict[str, Any]]) -> dict[str, Any]:
        texts = [r["task"] for r in rows]
        t0 = time.perf_counter()
        X, meta = probe.encoder.encode_fused(texts)
        enc_ms = round(((time.perf_counter() - t0) * 1000.0) / max(1, len(rows)), 4)
        pred_agent = probe.agent_clf.predict(X)
        pred_comp = probe.complexity_clf.predict(X)
        pred_srch = probe.search_clf.predict(X)
        return {
            "samples": len(rows),
            "ms_per_sample": enc_ms,
            "agent_accuracy": round(float(accuracy_score([r["agent"] for r in rows], pred_agent)), 4),
            "agent_macro_f1": round(float(f1_score([r["agent"] for r in rows], pred_agent, average="macro", zero_division=0)), 4),
            "complexity_accuracy": round(float(accuracy_score([r["complexity"] for r in rows], pred_comp)), 4),
            "search_accuracy": round(float(accuracy_score([int(r["needs_search"]) for r in rows], pred_srch)), 4),
            "backend": meta["backend"],
        }

    val_metrics = _eval(val_rows)
    test_metrics = _eval(test_rows)

    # Cached vs uncached single-query latency benchmark
    sample_q = test_rows[0]["task"] if test_rows else "write a python script"
    t_uncached0 = time.perf_counter()
    _ = probe.analyze(sample_q + " [bench]")
    uncached_ms = round((time.perf_counter() - t_uncached0) * 1000.0, 3)
    t_cached0 = time.perf_counter()
    _ = probe.analyze(sample_q + " [bench]")
    cached_ms = round((time.perf_counter() - t_cached0) * 1000.0, 4)

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "agent_clf": probe.agent_clf,
            "intent_clf": probe.intent_clf,
            "complexity_clf": probe.complexity_clf,
            "search_clf": probe.search_clf,
            "backend": fit_info["backend"],
            "model_name": probe.encoder.model_name,
        },
        artifacts_dir / "semantic_understanding.joblib",
    )

    report = {
        "backend": fit_info["backend"],
        "fused_dim": fit_info["fused_dim"],
        "val": val_metrics,
        "test": test_metrics,
        "single_query_uncached_ms": uncached_ms,
        "single_query_cached_ms": cached_ms,
    }
    eval_dir = datasets_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "phase3_understanding.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
