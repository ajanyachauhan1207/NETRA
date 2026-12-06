"""Deterministic checks for the security tools and API hardening."""

import hashlib
import hmac
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from core import db as db_mod
from core import sec_tools

FAKE_KEY = "AIza" + "B" * 35


def _build(root: Path) -> None:
    (root / "agents").mkdir()
    (root / "core").mkdir()
    (root / "workspace").mkdir()
    (root / ".gitignore").write_text(".env\nworkspace/\n")
    (root / ".env").write_text(f"GEMINI_API_KEY={FAKE_KEY}\n")
    (root / "leaked.py").write_text(f'key = "{FAKE_KEY}"\n')
    (root / "workspace" / "ignored.py").write_text(f'key = "{FAKE_KEY}"\n')
    (root / "bad.py").write_text(
        "import pickle, subprocess\n"
        "pickle.loads(x)\n"
        "subprocess.run(c, shell=True)\n"
        "# eval(commented)\n"
    )
    (root / "requirements.txt").write_text("fastapi==0.1\nhttpx\n")
    (root / "agents" / "code.py").write_text("_a = A(tools=[run_python])\n")
    (root / "core" / "tools.py").write_text(
        "def run_python(p):\n    return subprocess.run([p])\n"
    )


def main() -> None:
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        _build(root)
        sec_tools.ROOT = root

        secrets = json.loads(sec_tools.scan_secrets())
        files = {f["file"] for f in secrets["findings"]}
        results.append(("finds key in leaked.py", "leaked.py" in files))
        results.append(("skips workspace folder", not any("workspace" in x for x in files)))
        results.append(("does not flag .env as a leak", ".env" not in files))
        results.append(("never prints full key", FAKE_KEY not in json.dumps(secrets)))
        results.append(("env is gitignored", secrets["env_file"]["gitignored"] is True))

        code = json.loads(sec_tools.scan_code())
        issues = {f["issue"] for f in code["findings"]}
        results.append(("flags pickle", "unsafe pickle load" in issues))
        results.append(("flags shell=True", "subprocess with shell=True" in issues))
        results.append(("ignores commented eval", "eval/exec call" not in issues))

        deps = json.loads(sec_tools.check_dependencies())
        results.append(("finds unpinned httpx", deps["unpinned"] == ["httpx"]))

        audit = json.loads(sec_tools.audit_agent_tools())
        sev = {f["severity"] for f in audit["findings"]}
        results.append(("flags run_python env leak", "high" in sev))

        try:
            sec_tools._resolve("../outside")
            results.append(("blocks path escape", False))
        except ValueError:
            results.append(("blocks path escape", True))

    # API & RBAC hardening checks
    client = TestClient(app)
    rbac_cfg = json.dumps(
        {
            "tok-v": {"user": "alice", "role": "viewer"},
            "tok-a": {"user": "carol", "role": "admin"},
        }
    )
    with tempfile.TemporaryDirectory() as tmp:
        dbp = Path(tmp) / "sec_api.db"
        orig_db = db_mod.DEFAULT_DB_PATH
        db_mod.DEFAULT_DB_PATH = dbp
        try:
            # 1. Production mode without keys fails closed (503)
            with patch.dict(os.environ, {"NETRA_ENV": "production", "NETRA_API_KEY": "", "NETRA_RBAC_KEYS": ""}):
                r_prod = client.get("/workspace/files")
                results.append(("production mode without keys fails closed (503)", r_prod.status_code == 503))

            # 2. Protected read endpoints + security headers + cross-project upload + audit + HMAC webhook
            with patch.dict(
                os.environ,
                {
                    "NETRA_ENV": "development",
                    "NETRA_RBAC_KEYS": rbac_cfg,
                    "NETRA_API_KEY": "",
                    "NETRA_WEBHOOK_SECRET": "super-secret-hook",
                },
            ):
                results.append(("unauth GET /workspace/files -> 401", client.get("/workspace/files").status_code == 401))
                results.append(("unauth GET /templates -> 401", client.get("/templates").status_code == 401))
                results.append(("unauth GET /memory/stats -> 401", client.get("/memory/stats").status_code == 401))

                r_view = client.get("/templates", headers={"X-API-Key": "tok-v"})
                results.append(("viewer GET /templates -> 200", r_view.status_code == 200))
                results.append(
                    (
                        "security headers present",
                        r_view.headers.get("X-Content-Type-Options") == "nosniff"
                        and r_view.headers.get("X-Frame-Options") == "DENY"
                        and "Content-Security-Policy" in r_view.headers,
                    )
                )
                results.append(
                    (
                        "viewer blocked from GET /admin/audit (403)",
                        client.get("/admin/audit", headers={"X-API-Key": "tok-v"}).status_code == 403,
                    )
                )

                # Cross-project traversal blocked
                r_trav = client.post(
                    "/workspace/upload",
                    json={"filename": "../projB/evil.txt", "content_b64": "aGk=", "project_id": "projA"},
                    headers={"X-API-Key": "tok-a"},
                )
                results.append(("blocks cross-project upload traversal (400)", r_trav.status_code == 400))

                # Webhook HMAC verification
                payload = json.dumps({"task": "audit workspace"}).encode("utf-8")
                sig = "sha256=" + hmac.new(b"super-secret-hook", payload, hashlib.sha256).hexdigest()
                r_bad_sig = client.post(
                    "/webhooks/gh",
                    content=payload,
                    headers={"Content-Type": "application/json", "X-Webhook-Signature": "sha256=bad"},
                )
                results.append(("webhook rejects invalid HMAC (401)", r_bad_sig.status_code == 401))

                r_good_sig = client.post(
                    "/webhooks/gh",
                    content=payload,
                    headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
                )
                results.append(("webhook accepts valid HMAC (200)", r_good_sig.status_code == 200))

                r_audit = client.get("/admin/audit", headers={"X-API-Key": "tok-a"})
                results.append(
                    (
                        "admin GET /admin/audit returns webhook_trigger",
                        r_audit.status_code == 200
                        and any(e["action"] == "webhook_trigger" for e in r_audit.json().get("entries", [])),
                    )
                )
        finally:
            db_mod.DEFAULT_DB_PATH = orig_db

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()