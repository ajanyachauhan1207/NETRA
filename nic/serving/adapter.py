"""Phase 1 NIC serving adapter wrapping existing NETRA neural_router & telemetry."""

import time

from core.neural_router import brain_status, predict_execution_strategy
from core.telemetry import snapshot as telemetry_snapshot
from nic.config.settings import NICConfig, get_nic_config
from nic.decision.schemas import NICRecommendation, NICRequest
from nic.telemetry.schema import NICShadowRecord, record_shadow_comparison

# Transparent baseline estimates used until Phase 5 trained predictors are active.
_BASELINE_LATENCY_MS = {"fast": 650.0, "balanced": 1200.0, "pro": 2600.0}
_BASELINE_TOKENS = {"low": 220, "medium": 550, "high": 1250}


class NICServingAdapter:
    """Clean boundary between NETRA orchestration and NIC intelligence predictions."""

    def __init__(self, config: NICConfig | None = None) -> None:
        self._config = config

    @property
    def config(self) -> NICConfig:
        return self._config or get_nic_config()

    def _baseline_estimates(self, tier: str, complexity: str, needs_search: bool) -> tuple[float, int]:
        try:
            snap = telemetry_snapshot()
            gem_avg = float(snap.get("latencies", {}).get("gemini_api_ms", {}).get("avg_ms") or 0.0)
            srch_avg = float(snap.get("latencies", {}).get("search_ms", {}).get("avg_ms") or 0.0)
        except Exception:
            gem_avg = 0.0
            srch_avg = 0.0
        base_lat = gem_avg if gem_avg > 0 else _BASELINE_LATENCY_MS.get(tier, 1200.0)
        if needs_search:
            base_lat += srch_avg if srch_avg > 0 else 450.0
        return round(base_lat, 1), _BASELINE_TOKENS.get(complexity, 550)

    def recommend(self, req: NICRequest) -> NICRecommendation:
        """Produce a structured NICRecommendation without mutating NETRA execution state."""
        t0 = time.perf_counter()
        cfg = self.config
        strat = predict_execution_strategy(req.task)
        st = brain_status()
        model_ver = str(st.get("version") or "baseline-v1")

        conf = float(strat.get("confidence") or 0.0)
        band = strat.get("band", "low")
        if conf >= cfg.thresholds.high:
            band = "high"
        elif conf >= cfg.thresholds.medium:
            band = "medium"
        else:
            band = "low"

        agents = (
            [req.explicit_agent]
            if req.explicit_agent
            else (list(strat["workflow"]) if strat.get("multi_agent") and strat.get("workflow") else [str(strat.get("agent") or "research")])
        )
        tier = req.explicit_tier or str(strat.get("tier") or "balanced")
        if tier not in ("fast", "balanced", "pro"):
            tier = "balanced"

        complexity = str(strat.get("complexity") or "medium")
        if complexity not in ("low", "medium", "high"):
            complexity = "medium"

        needs_search = bool(strat.get("needs_search", False))
        if req.depth == "detailed" and needs_search:
            search_strategy = "deep"
        elif needs_search:
            search_strategy = "targeted"
        else:
            search_strategy = "none"

        exec_mode = (
            "multi_agent"
            if len(agents) > 1
            else ("direct" if complexity == "low" and not needs_search else "single_agent")
        )
        pred_lat, pred_tok = self._baseline_estimates(tier, complexity, needs_search)
        routing_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        fallback = (
            "direct"
            if band == "high"
            else ("keyword_tiebreak" if band == "medium" else "llm_fast_router")
        )

        rec = NICRecommendation(
            intent=str(strat.get("intent") or "simple_qa"),
            agents=agents,
            model_tier=tier,  # type: ignore[arg-type]
            search_strategy=search_strategy,  # type: ignore[arg-type]
            needs_memory=bool(strat.get("needs_memory", False)),
            execution_mode=exec_mode,  # type: ignore[arg-type]
            complexity=complexity,  # type: ignore[arg-type]
            predicted_latency_ms=pred_lat,
            predicted_tokens=pred_tok,
            confidence=round(conf, 4),
            confidence_band=band,  # type: ignore[arg-type]
            uncertainty={
                "is_ood": band == "low",
                "calibration_applied": False,
                "baseline_estimate": True,
            },
            explanation=f"NIC Phase 1 adapter ({model_ver}) -> intent={strat.get('intent')}, band={band} ({conf:.2f})",
            fallback_recommendation=fallback,
            deployment_mode=cfg.deployment_mode,
            model_version=model_ver,
            routing_latency_ms=routing_ms,
        )

        if cfg.deployment_mode == "shadow":
            legacy_agent = str(strat.get("agent") or "research")
            legacy_tier = str(strat.get("tier") or "balanced")
            record_shadow_comparison(
                NICShadowRecord(
                    ts=time.time(),
                    task_preview=req.task[:120],
                    nic_intent=rec.intent,
                    nic_agents=rec.agents,
                    nic_tier=rec.model_tier,
                    nic_search=rec.search_strategy,
                    nic_confidence=rec.confidence,
                    legacy_agent=legacy_agent,
                    legacy_tier=legacy_tier,
                    agreed_agent=(legacy_agent in rec.agents),
                    agreed_tier=(legacy_tier == rec.model_tier),
                    routing_latency_ms=routing_ms,
                ),
                log_path=cfg.shadow_log_path,
            )
        return rec


_DEFAULT_ADAPTER = NICServingAdapter()


def recommend(task: str, **kwargs) -> NICRecommendation:
    """Convenience entry point to obtain an NICRecommendation for a task string."""
    return _DEFAULT_ADAPTER.recommend(NICRequest(task=task, **kwargs))
