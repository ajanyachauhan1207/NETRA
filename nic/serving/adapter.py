"""Phase 8 NIC serving adapter uniting MultiTaskNICNet, PerfPredictor, OODDetector & LinUCB."""

from pathlib import Path
import threading
import time
from typing import Any
import uuid

import numpy as np
import torch

from core.neural_router import CANONICAL_ORDER, brain_status, predict_execution_strategy
from nic.bandits.contextual_bandit import ConstrainedLinUCB
from nic.confidence.calibration import OODDetector, TemperatureScaler
from nic.config.settings import NICConfig, get_nic_config
from nic.decision.schemas import NICRecommendation, NICRequest
from nic.encoders.semantic_encoder import get_semantic_encoder
from nic.models.multitask_net import COMPLEXITIES, EXEC_MODES, SEARCH_MODES, TIERS, MultiTaskNICNet
from nic.performance.predictor import PredictivePerformanceNetwork
from nic.telemetry.schema import NICShadowRecord, record_shadow_comparison


class NICServingAdapter:
    """Unified NIC inference adapter supporting shadow, assisted, and active modes."""

    def __init__(self, config: NICConfig | None = None) -> None:
        self._config = config
        self._lock = threading.Lock()
        self._loaded = False
        self._mt_model: MultiTaskNICNet | None = None
        self._intent_vocab: list[str] = []
        self._ood: OODDetector | None = None
        self._temp: TemperatureScaler = TemperatureScaler(1.0)
        self._perf: PredictivePerformanceNetwork | None = None
        self._bandit: ConstrainedLinUCB | None = None

    @property
    def config(self) -> NICConfig:
        return self._config or get_nic_config()

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            art_dir = self.config.artifacts_dir
            ckpt_path = art_dir / "nic_multitask.pt"
            if ckpt_path.is_file():
                try:
                    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
                    model = MultiTaskNICNet(in_dim=ckpt["in_dim"], num_intents=len(ckpt["intent_vocab"]))
                    model.load_state_dict(ckpt["state_dict"])
                    model.eval()
                    self._mt_model = model
                    self._intent_vocab = list(ckpt["intent_vocab"])
                except Exception:
                    self._mt_model = None

            cal_path = art_dir / "nic_calibration.joblib"
            if cal_path.is_file():
                try:
                    import joblib

                    cal = joblib.load(cal_path)
                    ood = OODDetector(
                        sim_threshold=float(cal.get("sim_threshold", 0.25)),
                        entropy_threshold=float(cal.get("entropy_threshold", 0.80)),
                    )
                    ood.train_embeddings = cal.get("train_embeddings")
                    self._ood = ood
                    # Guard against over-sharpening on small val splits: only soften (T >= 1.0)
                    t_val = float(cal.get("temperature", 1.0))
                    self._temp = TemperatureScaler(t_val if t_val >= 1.0 else 1.0)
                except Exception:
                    self._ood = None

            perf = PredictivePerformanceNetwork(artifact_path=art_dir / "perf_predictor.joblib")
            if perf.artifact_path.is_file():
                try:
                    import joblib

                    pdata = joblib.load(perf.artifact_path)
                    perf._lat_reg = pdata.get("lat_reg")
                    perf._tok_reg = pdata.get("tok_reg")
                    perf._trained_samples = int(pdata.get("samples", 0))
                except Exception:
                    pass
            self._perf = perf

            bandit_path = art_dir / "nic_linucb.joblib"
            if bandit_path.is_file():
                try:
                    import joblib

                    bdata = joblib.load(bandit_path)
                    b = ConstrainedLinUCB(alpha=float(bdata.get("alpha", 0.20)))
                    b._A = bdata.get("A", b._A)
                    b._b = bdata.get("b", b._b)
                    b._counts = bdata.get("counts", b._counts)
                    self._bandit = b
                except Exception:
                    self._bandit = None

            self._loaded = True

    def status(self) -> dict[str, Any]:
        """Return loaded subsystem status for monitoring."""
        self._ensure_loaded()
        return {
            "deployment_mode": self.config.deployment_mode,
            "multitask_loaded": self._mt_model is not None,
            "calibration_loaded": self._ood is not None,
            "performance_trained": bool(self._perf and self._perf._lat_reg is not None),
            "bandit_loaded": self._bandit is not None,
        }

    def recommend(self, req: NICRequest) -> NICRecommendation:
        """Produce a structured NICRecommendation using MultiTaskNICNet + Perf + OOD + Bandit."""
        t0 = time.perf_counter()
        self._ensure_loaded()
        cfg = self.config
        legacy = predict_execution_strategy(req.task)
        legacy_agent = str(legacy.get("agent") or "research")
        legacy_tier = str(legacy.get("tier") or "balanced")

        if self._mt_model is not None:
            enc = get_semantic_encoder()
            X_np, _ = enc.encode_fused([req.task])
            emb = X_np[0, : enc.embedding_dim]
            with torch.no_grad():
                out = self._mt_model(torch.tensor(X_np, dtype=torch.float32))
            ag_logits = out["agent"][0].numpy().reshape(1, -1)
            ag_probs = self._temp.predict_proba(ag_logits)[0]
            ag_idx = int(np.argmax(ag_probs))
            primary_agent = CANONICAL_ORDER[ag_idx]
            multi_probs = torch.sigmoid(out["multi_agent"][0]).numpy()
            agents = [CANONICAL_ORDER[i] for i, p in enumerate(multi_probs) if p >= 0.5] or [primary_agent]
            intent = self._intent_vocab[int(out["intent"][0].argmax().item())] if self._intent_vocab else str(legacy.get("intent") or "simple_qa")
            tier = TIERS[int(out["tier"][0].argmax().item())]
            search_strategy = SEARCH_MODES[int(out["search"][0].argmax().item())]
            needs_memory = float(torch.sigmoid(out["memory"][0]).item()) >= 0.5
            exec_mode = EXEC_MODES[int(out["exec_mode"][0].argmax().item())]
            complexity = COMPLEXITIES[int(out["complexity"][0].argmax().item())]

            if self._ood is not None:
                ood_info = self._ood.assess(emb, ag_probs, cfg.thresholds.high, cfg.thresholds.medium)
                conf = float(ood_info["confidence"])
                band = str(ood_info["band"])
                uncertainty: dict[str, float | bool] = {
                    "entropy": float(ood_info["entropy"]),
                    "max_cosine_sim": float(ood_info["max_cosine_sim"]),
                    "is_ood": bool(ood_info["is_ood"]),
                    "calibration_applied": True,
                }
            else:
                conf = round(float(ag_probs[ag_idx]), 4)
                band = "high" if conf >= cfg.thresholds.high else ("medium" if conf >= cfg.thresholds.medium else "low")
                uncertainty = {"is_ood": band == "low", "calibration_applied": False}
            model_ver = "nic-multitask-pt"
        else:
            agents = list(legacy["workflow"]) if legacy.get("multi_agent") and legacy.get("workflow") else [legacy_agent]
            intent = str(legacy.get("intent") or "simple_qa")
            tier = legacy_tier
            complexity = str(legacy.get("complexity") or "medium")
            needs_search = bool(legacy.get("needs_search", False))
            search_strategy = "deep" if (req.depth == "detailed" and needs_search) else ("targeted" if needs_search else "none")
            needs_memory = bool(legacy.get("needs_memory", False))
            exec_mode = "multi_agent" if len(agents) > 1 else ("direct" if complexity == "low" and not needs_search else "single_agent")
            conf = float(legacy.get("confidence") or 0.0)
            band = str(legacy.get("band") or "low")
            uncertainty = {"is_ood": band == "low", "calibration_applied": False}
            model_ver = str(brain_status().get("version") or "legacy-mlp")

        if req.explicit_agent:
            agents = [req.explicit_agent]
        if req.explicit_tier:
            tier = req.explicit_tier
        if req.depth == "detailed" and search_strategy == "targeted":
            search_strategy = "deep"

        perf_est = (self._perf or PredictivePerformanceNetwork()).estimate(
            tier=tier,
            complexity=complexity,
            search_strategy=search_strategy,
            needs_memory=needs_memory,
            exec_mode=exec_mode,
        )
        uncertainty["baseline_estimate"] = perf_est.estimation_source == "baseline_fallback"

        if self._bandit is not None:
            ctx = ConstrainedLinUCB.build_context(
                complexity=complexity,
                needs_search=search_strategy != "none",
                needs_memory=needs_memory,
                char_len=len(req.task),
                confidence=conf,
            )
            b_pick = self._bandit.select_arm(ctx, complexity=complexity, requires_search=search_strategy != "none", shadow_only=True)
            uncertainty["bandit_prefers_different"] = b_pick["arm_key"] != f"{tier}:{search_strategy}"

        routing_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        fallback = "direct" if band == "high" else ("keyword_tiebreak" if band == "medium" else "llm_fast_router")
        req_id = req.request_id or uuid.uuid4().hex[:12]

        rec = NICRecommendation(
            request_id=req_id,
            intent=intent,
            agents=agents,
            model_tier=tier,  # type: ignore[arg-type]
            search_strategy=search_strategy,  # type: ignore[arg-type]
            needs_memory=needs_memory,
            execution_mode=exec_mode,  # type: ignore[arg-type]
            complexity=complexity,  # type: ignore[arg-type]
            predicted_latency_ms=perf_est.predicted_total_latency_ms,
            predicted_tokens=perf_est.predicted_tokens,
            confidence=round(conf, 4),
            confidence_band=band,  # type: ignore[arg-type]
            uncertainty=uncertainty,
            explanation=f"NIC ({model_ver}, perf={perf_est.estimation_source}) -> intent={intent}, band={band} ({conf:.2f})",
            fallback_recommendation=fallback,
            deployment_mode=cfg.deployment_mode,
            model_version=model_ver,
            routing_latency_ms=routing_ms,
        )

        if cfg.deployment_mode == "shadow":
            is_ood = bool(uncertainty.get("is_ood", False))
            record_shadow_comparison(
                NICShadowRecord(
                    request_id=req_id,
                    ts=time.time(),
                    task_preview=req.task[:120],
                    nic_intent=rec.intent,
                    nic_agents=rec.agents,
                    predicted_agent=rec.agents[0] if rec.agents else None,
                    actual_selected_agent=legacy_agent,
                    nic_tier=rec.model_tier,
                    actual_model_tier=req.explicit_tier or legacy_tier,
                    nic_search=rec.search_strategy,
                    actual_search_strategy=None,
                    nic_confidence=rec.confidence,
                    confidence_band=rec.confidence_band,
                    is_ood=is_ood,
                    predicted_latency_ms=rec.predicted_latency_ms,
                    actual_latency_ms=None,
                    predicted_tokens=rec.predicted_tokens,
                    actual_tokens=None,
                    fallback_status=rec.fallback_recommendation,
                    legacy_agent=legacy_agent,
                    legacy_tier=legacy_tier,
                    agreed_agent=(legacy_agent in rec.agents),
                    agreed_tier=((req.explicit_tier or legacy_tier) == rec.model_tier),
                    agreed_search=None,
                    routing_latency_ms=routing_ms,
                    deployment_mode=cfg.deployment_mode,
                ),
                log_path=cfg.shadow_log_path,
            )
        return rec


_DEFAULT_ADAPTER = NICServingAdapter()


def recommend(task: str, **kwargs) -> NICRecommendation:
    """Convenience entry point to obtain an NICRecommendation for a task string."""
    return _DEFAULT_ADAPTER.recommend(NICRequest(task=task, **kwargs))
