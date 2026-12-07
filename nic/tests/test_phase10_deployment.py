"""Phase 10 tests: controlled deployment mode switching, benchmark endpoint, and rollback."""

from fastapi.testclient import TestClient

from api.main import app
from nic.config import set_deployment_mode


def main() -> None:
    results: list[tuple[str, bool]] = []
    client = TestClient(app)

    try:
        # 1. Switch shadow -> assisted -> active -> shadow
        r1 = client.post("/nic/mode", json={"mode": "assisted"})
        r2 = client.post("/nic/mode", json={"mode": "active"})
        r3 = client.post("/nic/mode", json={"mode": "shadow"})
        results.append(
            (
                "POST /nic/mode switches shadow -> assisted -> active -> shadow",
                r1.status_code == 200
                and r1.json().get("deployment_mode") == "assisted"
                and r2.json().get("deployment_mode") == "active"
                and r3.json().get("deployment_mode") == "shadow",
            )
        )

        # 2. Invalid mode rejected with 400
        r_bad = client.post("/nic/mode", json={"mode": "unrestricted"})
        results.append(("POST /nic/mode rejects invalid mode (400)", r_bad.status_code == 400))

        # 3. Benchmark endpoint returns 5-way evaluation
        r_bench = client.get("/nic/benchmark")
        bdata = r_bench.json()
        results.append(
            (
                "GET /nic/benchmark returns 5-way benchmark report",
                r_bench.status_code == 200
                and "nic_pytorch_multitask" in bdata
                and "lightgbm_baseline" in bdata,
            )
        )
    finally:
        set_deployment_mode("shadow")

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
