"""NIC 2.0 Phase 3 Predictive Performance Network: separate targets, missing-safe filtering & CV comparison."""

import json
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel

from core.telemetry import snapshot as telemetry_snapshot

EstimationSource = Literal["trained_model", "telemetry_adjusted", "baseline_fallback"]

_BASE_MODEL_MS = {"fast": 550.0, "balanced": 1150.0, "pro": 2400.0}
_BASE_TOKENS = {"low": 200, "medium": 520, "high": 1200}
_BASE_SEARCH_MS = {"none": 0.0, "targeted": 420.0, "deep": 950.0}
_BASE_MEMORY_MS = 18.0
_BASE_AGENT_OVERHEAD_MS = {"direct": 0.0, "single_agent": 380.0, "multi_agent": 1100.0}
_BASE_COMPLETION = {"low": 0.96, "medium": 0.91, "high": 0.84}
_BASE_QUALITY = {"fast": 0.82, "balanced": 0.89, "pro": 0.94}


class PerformanceEstimate(BaseModel):
    predicted_model_latency_ms: float
    predicted_search_latency_ms: float
    predicted_memory_latency_ms: float
    predicted_agent_duration_ms: float
    predicted_total_latency_ms: float
    predicted_tokens: int
    completion_probability: float
    expected_quality: float
    estimation_source: EstimationSource
    measured_telemetry_samples: dict[str, int]


def _rows_to_matrix(rows: list[dict[str, Any]]) -> np.ndarray:
    mats = []
    for r in rows:
        tier = str(r.get("tier", "balanced"))
        comp = str(r.get("complexity", "medium"))
        srch = "targeted" if r.get("needs_search") else "none"
        mem = bool(r.get("needs_memory", False))
        multi = len(r.get("agents") or []) > 1
        char_len = float(len(str(r.get("task") or "")))
        mats.append(
            [
                1.0 if tier == "fast" else 0.0,
                1.0 if tier == "balanced" else 0.0,
                1.0 if tier == "pro" else 0.0,
                1.0 if comp == "low" else 0.0,
                1.0 if comp == "medium" else 0.0,
                1.0 if comp == "high" else 0.0,
                1.0 if srch != "none" else 0.0,
                1.0 if srch == "deep" else 0.0,
                1.0 if mem else 0.0,
                1.0 if multi else 0.0,
                min(2.0, char_len / 150.0),
            ]
        )
    return np.asarray(mats, dtype=np.float32)


def _compare_regressors(X: np.ndarray, y_raw: np.ndarray) -> tuple[Any, dict[str, Any]]:
    """Compare Ridge, GradientBoostingRegressor, and LGBMRegressor via 3-fold CV MAE/RMSE."""
    from lightgbm import LGBMRegressor
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.metrics import mean_absolute_error, root_mean_squared_error
    from sklearn.model_selection import KFold

    y_log = np.log1p(y_raw)
    n_splits = min(3, len(y_raw))
    kf = KFold(n_splits=n_splits, shuffle=True, random_state=42)

    candidates = {
        "ridge": lambda: Ridge(alpha=1.0),
        "gbr": lambda: GradientBoostingRegressor(max_depth=2, n_estimators=40, learning_rate=0.08, random_state=42),
        "lgbm": lambda: LGBMRegressor(n_estimators=40, max_depth=3, min_child_samples=3, learning_rate=0.08, random_state=42, verbosity=-1),
    }

    report: dict[str, Any] = {}
    best_name = "ridge"
    best_mae = float("inf")

    for name, factory in candidates.items():
        oof_preds = np.zeros_like(y_raw, dtype=np.float64)
        for tr_i, va_i in kf.split(X):
            est = factory()
            est.fit(X[tr_i], y_log[tr_i])
            oof_preds[va_i] = np.expm1(np.maximum(0.0, est.predict(X[va_i])))
        mae = round(float(mean_absolute_error(y_raw, oof_preds)), 2)
        rmse = round(float(root_mean_squared_error(y_raw, oof_preds)), 2)
        report[name] = {"cv_mae": mae, "cv_rmse": rmse}
        if mae < best_mae:
            best_mae = mae
            best_name = name

    winner = candidates[best_name]()
    winner.fit(X, y_log)
    return winner, {"selected": best_name, "samples": int(len(y_raw)), "candidates": report}


class PredictivePerformanceNetwork:
    """Predicts separate latency, token, completion, and quality targets with transparent provenance."""

    def __init__(self, artifact_path: Path = Path("model_artifacts") / "perf_predictor.joblib") -> None:
        self.artifact_path = artifact_path
        self._lat_reg = None
        self._tok_reg = None
        self._model_lat_reg = None
        self._search_lat_reg = None
        self._trained_samples = 0

    @staticmethod
    def _row_to_vec(tier: str, complexity: str, search_strategy: str, needs_memory: bool, exec_mode: str, char_len: int = 80) -> np.ndarray:
        return np.array(
            [
                1.0 if tier == "fast" else 0.0,
                1.0 if tier == "balanced" else 0.0,
                1.0 if tier == "pro" else 0.0,
                1.0 if complexity == "low" else 0.0,
                1.0 if complexity == "medium" else 0.0,
                1.0 if complexity == "high" else 0.0,
                1.0 if search_strategy != "none" else 0.0,
                1.0 if search_strategy == "deep" else 0.0,
                1.0 if needs_memory else 0.0,
                1.0 if exec_mode == "multi_agent" else 0.0,
                min(2.0, float(char_len) / 150.0),
            ],
            dtype=np.float32,
        )

    def fit_from_records(
        self,
        records: list[dict[str, Any]],
        min_samples: int = 10,
        eval_out_path: Path | None = None,
    ) -> dict[str, Any]:
        """Train separate regressors on strictly non-null measured rows (never treating missing as 0)."""
        import joblib

        lat_rows = [r for r in records if r.get("latency_ms") is not None and float(r["latency_ms"]) > 0]
        if len(lat_rows) < min_samples:
            return {"trained": False, "measured_samples": len(lat_rows), "required": min_samples}

        X_lat = _rows_to_matrix(lat_rows)
        y_lat = np.array([float(r["latency_ms"]) for r in lat_rows], dtype=np.float32)
        self._lat_reg, lat_eval = _compare_regressors(X_lat, y_lat)

        tok_rows = [r for r in records if r.get("tokens") is not None and float(r["tokens"]) > 0]
        tok_eval: dict[str, Any] = {"samples": len(tok_rows), "trained": False}
        if len(tok_rows) >= min_samples:
            X_tok = _rows_to_matrix(tok_rows)
            y_tok = np.array([float(r["tokens"]) for r in tok_rows], dtype=np.float32)
            self._tok_reg, tok_eval = _compare_regressors(X_tok, y_tok)
            tok_eval["trained"] = True

        # Separate optional sub-targets when real measurements exist
        srch_rows = [r for r in records if r.get("search_ms") is not None and float(r["search_ms"]) > 0]
        if len(srch_rows) >= min_samples:
            self._search_lat_reg, _ = _compare_regressors(_rows_to_matrix(srch_rows), np.array([float(r["search_ms"]) for r in srch_rows], dtype=np.float32))

        self._trained_samples = len(lat_rows)
        self.artifact_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "lat_reg": self._lat_reg,
                "tok_reg": self._tok_reg,
                "search_lat_reg": self._search_lat_reg,
                "samples": self._trained_samples,
            },
            self.artifact_path,
        )
        summary = {
            "trained": True,
            "measured_samples": len(lat_rows),
            "token_samples": len(tok_rows),
            "search_measured_samples": len(srch_rows),
            "latency_cv": lat_eval,
            "tokens_cv": tok_eval,
        }
        if eval_out_path is not None:
            eval_out_path.parent.mkdir(parents=True, exist_ok=True)
            eval_out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary

    def estimate(
        self,
        *,
        tier: str = "balanced",
        complexity: str = "medium",
        search_strategy: str = "none",
        needs_memory: bool = False,
        exec_mode: str = "single_agent",
        char_len: int = 80,
    ) -> PerformanceEstimate:
        """Return separate latency, token, completion, and quality estimates with explicit provenance."""
        snap = telemetry_snapshot()
        lats = snap.get("latencies", {})
        sample_counts = {
            k: int(lats.get(k, {}).get("count", 0))
            for k in ("gemini_api_ms", "search_ms", "memory_ms", "agent_ms")
        }
        has_live_telemetry = any(v > 0 for v in sample_counts.values())

        model_ms = float(lats.get("gemini_api_ms", {}).get("avg_ms") or 0.0) or _BASE_MODEL_MS.get(tier, 1150.0)
        search_ms = (
            (float(lats.get("search_ms", {}).get("avg_ms") or 0.0) or _BASE_SEARCH_MS.get(search_strategy, 420.0))
            if search_strategy != "none"
            else 0.0
        )
        memory_ms = (
            (float(lats.get("memory_ms", {}).get("avg_ms") or 0.0) or _BASE_MEMORY_MS)
            if needs_memory
            else 0.0
        )
        agent_ms = (
            (float(lats.get("agent_ms", {}).get("avg_ms") or 0.0) or _BASE_AGENT_OVERHEAD_MS.get(exec_mode, 380.0))
            if exec_mode != "direct"
            else 0.0
        )
        tokens = _BASE_TOKENS.get(complexity, 520)

        source: EstimationSource = "telemetry_adjusted" if has_live_telemetry else "baseline_fallback"

        if self._lat_reg is not None:
            x = self._row_to_vec(tier, complexity, search_strategy, needs_memory, exec_mode, char_len).reshape(1, -1)
            total_ms = float(np.expm1(max(0.0, float(self._lat_reg.predict(x)[0]))))
            if self._tok_reg is not None:
                tokens = max(32, int(round(float(np.expm1(max(0.0, float(self._tok_reg.predict(x)[0])))))))
            if self._search_lat_reg is not None and search_strategy != "none":
                search_ms = float(np.expm1(max(0.0, float(self._search_lat_reg.predict(x)[0]))))
            source = "trained_model"
        else:
            total_ms = model_ms + search_ms + memory_ms + agent_ms

        retries = int(snap.get("counters", {}).get("retries_total", 0))
        retry_penalty = min(0.15, retries * 0.015)
        comp_prob = round(max(0.5, _BASE_COMPLETION.get(complexity, 0.91) - retry_penalty), 4)
        quality = round(_BASE_QUALITY.get(tier, 0.89), 4)

        return PerformanceEstimate(
            predicted_model_latency_ms=round(model_ms, 2),
            predicted_search_latency_ms=round(search_ms, 2),
            predicted_memory_latency_ms=round(memory_ms, 2),
            predicted_agent_duration_ms=round(agent_ms, 2),
            predicted_total_latency_ms=round(max(total_ms, model_ms), 2),
            predicted_tokens=int(tokens),
            completion_probability=comp_prob,
            expected_quality=quality,
            estimation_source=source,
            measured_telemetry_samples=sample_counts,
        )
