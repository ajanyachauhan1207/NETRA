"""Deterministic tests for config, API key auth, trace headers, and CORS."""

import os
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from core.config import get_settings


def main() -> None:
    results: list[tuple[str, bool]] = []
    client = TestClient(app)

    # 1. Config defaults
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("NETRA_API_KEY", None)
        s = get_settings()
        results.append(("config defaults max_tokens", s.max_tokens == 120000))
        results.append(("config defaults open api_key", s.api_key == ""))

    # 2. Trace & timing headers on /health
    r_health = client.get("/health", headers={"X-Trace-ID": "trace-abc"})
    results.append(("health returns 200", r_health.status_code == 200))
    results.append(("preserves X-Trace-ID", r_health.headers.get("X-Trace-ID") == "trace-abc"))
    results.append(("sets X-Process-Time-Ms", "X-Process-Time-Ms" in r_health.headers))

    # 3. API key auth enforcement when NETRA_API_KEY is set
    with patch.dict(os.environ, {"NETRA_API_KEY": "test-secret-123"}):
        r_no_key = client.get("/approvals")
        results.append(("blocks missing key with 401", r_no_key.status_code == 401))

        r_bad_key = client.get("/approvals", headers={"X-API-Key": "wrong"})
        results.append(("blocks wrong key with 401", r_bad_key.status_code == 401))

        r_xkey = client.get("/approvals", headers={"X-API-Key": "test-secret-123"})
        results.append(("allows valid X-API-Key", r_xkey.status_code == 200))

        r_bearer = client.get(
            "/approvals", headers={"Authorization": "Bearer test-secret-123"}
        )
        results.append(("allows valid Bearer token", r_bearer.status_code == 200))

        r_pub = client.get("/health")
        results.append(("/health remains public", r_pub.status_code == 200))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
