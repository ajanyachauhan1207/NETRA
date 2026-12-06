"""Deterministic tests for versioned schema migrations and multi-user RBAC."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from core import db as db_mod
from core import migrations, rbac


def main() -> None:
    results: list[tuple[str, bool]] = []
    client = TestClient(app)

    # 1. Schema migrations: apply, idempotency, status
    with tempfile.TemporaryDirectory() as tmp:
        dbp = Path(tmp) / "mig.db"
        st0 = migrations.migration_status(dbp)
        results.append(("initially 2 pending migrations", len(st0["pending"]) == 2 and len(st0["applied"]) == 0))

        applied1 = migrations.run_migrations(dbp)
        results.append(("applies both migrations", applied1 == ["001_initial_tables", "002_indexes"]))

        applied2 = migrations.run_migrations(dbp)
        results.append(("migrations are idempotent", applied2 == []))

        st1 = migrations.migration_status(dbp)
        results.append(("no pending migrations remain", len(st1["pending"]) == 0 and len(st1["applied"]) == 2))

    # 2. Multi-user RBAC enforcement (viewer < runner < admin)
    rbac_cfg = json.dumps(
        {
            "tok-view": {"user": "alice", "role": "viewer"},
            "tok-run": {"user": "bob", "role": "runner"},
            "tok-adm": {"user": "carol", "role": "admin"},
        }
    )
    with tempfile.TemporaryDirectory() as tmp:
        dbp = Path(tmp) / "rbac.db"
        orig_db = db_mod.DEFAULT_DB_PATH
        db_mod.DEFAULT_DB_PATH = dbp
        try:
            with patch.dict(os.environ, {"NETRA_RBAC_KEYS": rbac_cfg, "NETRA_API_KEY": ""}):
                # Missing / invalid -> 401
                results.append(("missing token -> 401", client.get("/approvals").status_code == 401))
                results.append(("bad token -> 401", client.get("/approvals", headers={"X-API-Key": "nope"}).status_code == 401))

                # Viewer can read, cannot run or admin
                results.append(("viewer can GET /approvals", client.get("/approvals", headers={"X-API-Key": "tok-view"}).status_code == 200))
                results.append(("viewer blocked from POST /jobs (403)", client.post("/jobs", json={"task": "x"}, headers={"X-API-Key": "tok-view"}).status_code == 403))
                results.append(("viewer blocked from /admin/migrations (403)", client.get("/admin/migrations", headers={"X-API-Key": "tok-view"}).status_code == 403))

                # Runner can cancel/upload, cannot admin
                r_up = client.post("/workspace/upload", json={"filename": "rbac_test.txt", "content_b64": "aGk="}, headers={"Authorization": "Bearer tok-run"})
                results.append(("runner can upload (200)", r_up.status_code == 200))
                results.append(("runner blocked from /admin/migrate (403)", client.post("/admin/migrate", headers={"X-API-Key": "tok-run"}).status_code == 403))

                # Admin can run migrations and records audit_log
                r_mig = client.post("/admin/migrate", headers={"X-API-Key": "tok-adm"})
                results.append(("admin runs /admin/migrate (200)", r_mig.status_code == 200 and len(r_mig.json()["applied"]) == 2))

                with db_mod.connect(dbp) as con:
                    rows = con.execute("SELECT principal, role, action FROM audit_log").fetchall()
                results.append(("audit_log records carol/admin", rows == [("carol", "admin", "run_migrations")]))
        finally:
            db_mod.DEFAULT_DB_PATH = orig_db
            ws_file = Path("workspace") / "rbac_test.txt"
            if ws_file.is_file():
                ws_file.unlink()

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
