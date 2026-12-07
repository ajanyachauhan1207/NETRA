"""Phase 8 integration tests: NICServingAdapter (PyTorch+Perf+OOD+Bandit) & FastAPI endpoints."""

from fastapi.testclient import TestClient

from api.main import app
from nic.serving.adapter import _DEFAULT_ADAPTER


def main() -> None:
    results: list[tuple[str, bool]] = []

    st = _DEFAULT_ADAPTER.status()
    results.append(
        (
            "NICServingAdapter loads PyTorch, Calibration, Perf, and Bandit",
            st["multitask_loaded"]
            and st["calibration_loaded"]
            and st["performance_trained"]
            and st["bandit_loaded"],
        )
    )

    client = TestClient(app)

    r_st = client.get("/nic/status")
    results.append(("GET /nic/status returns 200 and deployment_mode", r_st.status_code == 200 and "deployment_mode" in r_st.json()))

    r_rec = client.post("/nic/recommend", json={"task": "scan the codebase for leaked API keys"})
    rdata = r_rec.json()
    results.append(
        (
            "POST /nic/recommend returns calibrated NICRecommendation",
            r_rec.status_code == 200
            and rdata.get("model_version") == "nic-multitask-pt"
            and "security" in rdata.get("agents", [])
            and rdata.get("uncertainty", {}).get("calibration_applied") is True,
        )
    )

    r_sh = client.get("/nic/shadow")
    results.append(("GET /nic/shadow records shadow comparison", r_sh.status_code == 200 and r_sh.json().get("count", 0) >= 1))

    # Active allowed-decisions enforcement & Shadow non-override
    from unittest.mock import patch
    from core import orchestrator
    from nic.decision import NICRecommendation

    with patch("nic.serving.recommend") as mock_nic, \
         patch("core.orchestrator.predict_execution_strategy", return_value={"agent": "research", "tier": "fast", "confidence": 0.9, "band": "high", "intent": "web_research"}), \
         patch("core.orchestrator.orchestrator.invoke", return_value={"task": "t", "agent": "research", "result": "ok", "status": "completed"}) as mock_inv:
        mock_nic.return_value = NICRecommendation(
            intent="coding", agents=["code"], model_tier="pro", search_strategy="none",
            needs_memory=False, execution_mode="single_agent", complexity="high",
            predicted_latency_ms=100, predicted_tokens=100, confidence=0.95,
            confidence_band="high", uncertainty={"is_ood": False}, explanation="t",
            fallback_recommendation="direct", deployment_mode="active", model_version="test",
        )
        orchestrator.run_task("t")
        st_act = mock_inv.call_args[0][0]
        # Default active_allowed_decisions = ("search_strategy", "model_tier"), so tier='pro' allowed, agent='code' NOT overridden
        results.append(("active_allowed_decisions enforces tier without unauthorized agent override", st_act.tier == "pro" and st_act.agent is None))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
