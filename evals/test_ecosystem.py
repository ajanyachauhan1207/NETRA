"""Deterministic tests for domain sub-sections, audio tool, and scheduler."""

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from core import jobs, plugins, scheduler, tools, vision_tools


def main() -> None:
    results: list[tuple[str, bool]] = []
    client = TestClient(app)

    # 1. Writer plugin maps as sub-section of 'code'
    plugins.load_plugins()
    writer_meta = next((p for p in plugins.list_plugins() if p["name"] == "writer"), None)
    results.append(("writer plugin has parent='code'", writer_meta is not None and writer_meta.get("parent") == "code"))

    # 2. Vision audio tool
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp).resolve()
        with patch.object(tools, "WORKSPACE", ws), patch.object(vision_tools, "WORKSPACE", ws):
            (ws / "bad.txt").write_text("hi")
            results.append(("audio rejects unsupported suffix", vision_tools.analyze_audio("bad.txt").startswith("Error:")))
            (ws / "note.wav").write_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt ")
            with patch.object(vision_tools, "generate", return_value=SimpleNamespace(text="Transcript: hello")):
                out = vision_tools.analyze_audio("note.wav")
                results.append(("audio transcribes wav", out == "Transcript: hello"))

    # 3. Automation scheduler + API routes
    with tempfile.TemporaryDirectory() as tmp:
        dbp = Path(tmp) / "sched.db"
        with patch.object(scheduler, "DB_PATH", dbp), patch.object(jobs, "DB_PATH", dbp):
            r_cr = client.post("/schedules", json={"name": "Nightly Audit", "task": "audit security", "mode": "task", "cron": "daily"})
            results.append(("POST /schedules creates schedule", r_cr.status_code == 200))
            sid = r_cr.json()["schedule_id"]

            r_ls = client.get("/schedules")
            results.append(("GET /schedules lists it", len(r_ls.json()["schedules"]) == 1))

            with patch.object(scheduler, "submit_job", return_value=SimpleNamespace(job_id="job123", status="queued")):
                r_run = client.post(f"/schedules/{sid}/run")
                results.append(("POST /schedules/{id}/run triggers job", r_run.status_code == 200 and r_run.json()["job_id"] == "job123"))

            r_del = client.delete(f"/schedules/{sid}")
            results.append(("DELETE /schedules/{id} removes it", r_del.status_code == 200))
            results.append(("DELETE missing schedule returns 404", client.delete(f"/schedules/{sid}").status_code == 404))

    # 4. Dashboard has sub-sections UI & schedule panel
    html = client.get("/").text
    results.append(("dashboard renders subSectionBar", "subSectionBar" in html and "schedulePanel" in html))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
