"""Deterministic tests for config, API key auth, trace headers, and CORS."""

import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import main as api_main
from api.main import app
from core import jobs, tools, trace
from core.agent import AgentResult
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

    # 4. Workspace file listing, reading, download, and path-traversal block
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp).resolve()
        (ws / "hello.py").write_text("print('hi')\n", encoding="utf-8")
        with patch.object(api_main, "WORKSPACE", ws), patch.object(tools, "WORKSPACE", ws):
            r_list = client.get("/workspace/files")
            results.append(("lists workspace files", r_list.status_code == 200 and r_list.json()["count"] == 1))
            r_read = client.get("/workspace/file", params={"path": "hello.py"})
            results.append(("reads workspace file", r_read.status_code == 200 and "print('hi')" in r_read.text))
            r_dl = client.get("/workspace/file", params={"path": "hello.py", "download": True})
            results.append(("downloads with attachment header", "attachment" in r_dl.headers.get("Content-Disposition", "")))
            r_esc = client.get("/workspace/file", params={"path": "../.env"})
            results.append(("blocks workspace path escape", r_esc.status_code == 400))

            import base64
            b64 = base64.b64encode(b"a,b\n1,2\n").decode("ascii")
            r_up = client.post("/workspace/upload", json={"filename": "up.csv", "content_b64": b64})
            results.append(("uploads file to workspace", r_up.status_code == 200 and (ws / "up.csv").is_file()))

            r_pup = client.post("/workspace/upload", json={"filename": "p.csv", "content_b64": b64, "project_id": "proj1"})
            r_plist = client.get("/workspace/files", params={"project_id": "proj1"})
            results.append(("project_id scopes workspace files", r_pup.status_code == 200 and r_plist.json()["count"] == 1))

            (ws / "plot.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00")
            r_png = client.get("/workspace/file", params={"path": "plot.png"})
            results.append(("serves PNG with image/png media type", r_png.status_code == 200 and r_png.headers.get("content-type", "").startswith("image/png")))

    # 5. Direct specialist selection on POST /task
    fake_mod = SimpleNamespace(run=lambda state: {"agent": "code", "result": f"direct:{state.agent}:{state.task}"})
    with patch.dict(api_main.AGENTS, {"code": fake_mod}):
        r_dir = client.post("/task", json={"task": "hello", "agent": "code", "require_approval": False})
    results.append(("direct agent bypasses router", r_dir.status_code == 200 and r_dir.json()["result"] == "direct:code:hello"))

    # 6. Rate limiting
    api_main._RATE_BUCKETS.clear()
    with patch.dict(os.environ, {"NETRA_RATE_LIMIT_PER_MIN": "2"}):
        r1 = client.get("/metrics")
        r2 = client.get("/metrics")
        r3 = client.get("/metrics")
    results.append(("rate limiter enforces 429 on 3rd call", r1.status_code == 200 and r2.status_code == 200 and r3.status_code == 429))

    # 7. Versioned trace + retention cleanup
    with tempfile.TemporaryDirectory() as tmp:
        orig_log = trace.LOG_PATH
        trace.LOG_PATH = Path(tmp) / "runs.jsonl"
        try:
            trace.log_run("code", "test", AgentResult(answer="ok", seconds=0.1, tokens=5), tier="pro", prompt_ver=trace.prompt_hash("sys"))
            rec = __import__("json").loads(trace.LOG_PATH.read_text().strip())
            results.append(("trace logs tier, models, and prompt_hash", rec["tier"] == "pro" and bool(rec["prompt_hash"])))
            r_cln = client.post("/admin/cleanup", params={"max_age_days": 30})
            results.append(("admin cleanup returns kept/removed", r_cln.status_code == 200 and r_cln.json()["logs"]["kept"] == 1))
        finally:
            trace.LOG_PATH = orig_log

    # 8. SSE job stream
    with tempfile.TemporaryDirectory() as tmp:
        orig_db = jobs.DB_PATH
        jobs.DB_PATH = Path(tmp) / "jobs.db"
        jobs.clear_jobs()
        try:
            def _emit_task(task: str, require_approval: bool = False):
                trace.emit_progress("tool_call", {"agent": "code", "tool": "run_python"})
                return api_main.TaskResponse(task=task, agent="code", result="done")

            with patch.object(jobs, "run_task", side_effect=_emit_task):
                j = jobs.submit_job("hi", mode="task")
                with client.stream("GET", f"/jobs/{j.job_id}/stream") as sr:
                    body = "".join(sr.iter_text())
                    results.append(("SSE stream emits granular progress and status", sr.status_code == 200 and "event: progress" in body and "run_python" in body))
        finally:
            jobs.DB_PATH = orig_db

    # 9. Containerized Docker code sandbox
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp).resolve()
        (ws / "s.py").write_text("print(1)\n")
        with patch.object(tools, "WORKSPACE", ws):
            with patch.dict(os.environ, {"NETRA_DOCKER_SANDBOX": "1"}), patch.object(
                tools.shutil, "which", return_value=None
            ):
                err_out = tools.run_python("s.py")
                results.append(("docker sandbox fails closed when docker missing", "not installed" in err_out))

            seen_cmd = []

            def fake_subproc(cmd, **kwargs):
                seen_cmd.append(cmd)
                return SimpleNamespace(returncode=0, stdout="1\n", stderr="")

            with patch.dict(os.environ, {"NETRA_DOCKER_SANDBOX": "1"}), patch.object(
                tools.shutil, "which", return_value="/usr/bin/docker"
            ), patch.object(tools.subprocess, "run", side_effect=fake_subproc):
                ok_out = tools.run_python("s.py")
                results.append(("docker sandbox runs isolated container", "exit=0" in ok_out and "--network=none" in seen_cmd[0] and "--read-only" in seen_cmd[0]))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
