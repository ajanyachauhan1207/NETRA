"""Phase 5 Predictive Performance Network: latency, tokens, completion & quality estimation."""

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


class PredictivePerformanceNetwork:
    """Predicts latency, tokens, completion probability, and quality with transparent fallbacks."""

    def __init__(self, artifact_path: Path = Path("model_artifacts") / "perf_predictor.joblib") -> None:
        self.artifact_path = artifact_path
        self._lat_reg = None
        self._tok_reg = None
        self._trained_samples = 0

    @staticmethod
    def _row_to_vec(tier: str, complexity: str, search_strategy: str, needs_memory: bool, exec_mode: str) -> np.ndarray:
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
            ],
            dtype=np.float32,
        )

    def fit_from_records(self, records: list[dict[str, Any]], min_samples: int = 10) -> dict[str, Any]:
        """Train Ridge regressors if sufficient real measured latency/token records exist."""
        import joblib
        from sklearn.linear_model import Ridge

        lat_rows = [r for r in records if r.get("latency_ms") is not None and float(r["latency_ms"]) > 0]
        if len(lat_rows) < min_samples:
            return {"trained": False, "measured_samples": len(lat_rows), "required": min_samples}

        X = np.vstack(
            [
                self._row_to_vec(
                    str(r.get("tier", "balanced")),
                    str(r.get("complexity", "medium")),
                    "targeted" if r.get("needs_search") else "none",
                    bool(r.get("needs_memory", False)),
                    "multi_agent" if len(r.get("agents") or []) > 1 else "single_agent",
                )
                for r in lat_rows
            ]
        )
        y_lat = np.log1p(np.array([float(r["latency_ms"]) for r in lat_rows], dtype=np.float32))
        self._lat_reg = Ridge(alpha=1.0).fit(X, y_lat)

        tok_rows = [r for r in lat_rows if r.get("tokens") is not None and float(r["tokens"]) > 0]
        if len(tok_rows) >= min_samples:
            X_tok = np.vstack(
                [
                    self._row_to_vec(
                        str(r.get("tier", "balanced")),
                        str(r.get("complexity", "medium")),
                        "targeted" if r.get("needs_search") else "none",
                        bool(r.get("needs_memory", False)),
                        "multi_agent" if len(r.get("agents") or []) > 1 else "single_agent",
                    )
                    for r in tok_rows
                ]
            )
            y_tok = np.log1p(np.array([float(r["tokens"]) for r in tok_rows], dtype=np.float32))
            self._tok_reg = Ridge(alpha=1.0).fit(X_tok, y_tok)

        self._trained_samples = len(lat_rows)
        self.artifact_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {"lat_reg": self._lat_reg, "tok_reg": self._tok_reg, "samples": self._trained_samples},
            self.artifact_path,
        )
        return {"trained": True, "measured_samples": len(lat_rows), "token_samples": len(tok_rows)}

    def estimate(
        self,
        *,
        tier: str = "balanced",
        complexity: str = "medium",
        search_strategy: str = "none",
        needs_memory: bool = False,
        exec_mode: str = "single_agent",
    ) -> PerformanceEstimate:
        """Return latency, token, completion, and quality estimates with explicit provenance."""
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
            x = self._row_to_vec(tier, complexity, search_strategy, needs_memory, exec_mode).reshape(1, -1)
            total_ms = float(np.expm1(max(0.0, float(self._lat_reg.predict(x)[0]))))
            if self._tok_reg is not None:
                tokens = max(32, int(round(float(np.expm1(max(0.0, float(self._tok_reg.predict(x)[0])))))))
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
