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

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
