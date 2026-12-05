"""Deterministic tests for background job queue, status, and cancellation."""

import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from api.main import cancel_job_route, create_job, get_job_status, get_jobs
from core import jobs
from core.models import JobRequest, TaskResponse


def main() -> None:
    results: list[tuple[str, bool]] = []
    orig_db = jobs.DB_PATH
    with tempfile.TemporaryDirectory() as tmp:
        jobs.DB_PATH = Path(tmp) / "test.db"
        jobs.clear_jobs()
        try:
            _run_checks(results)
        finally:
            jobs.DB_PATH = orig_db

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


def _run_checks(results: list[tuple[str, bool]]) -> None:

    fake_resp = TaskResponse(task="hi", agent="research", result="hello")
    with patch.object(jobs, "run_task", return_value=fake_resp):
        j = create_job(JobRequest(task="hi", mode="task"))
        deadline = time.time() + 5
        while time.time() < deadline:
            cur = get_job_status(j.job_id)
            if cur.status in ("completed", "failed"):
                break
            time.sleep(0.02)

    cur = get_job_status(j.job_id)
    results.append(("job completes", cur.status == "completed"))
    results.append(("job stores result", cur.result is not None and cur.result["result"] == "hello"))
    results.append(("GET /jobs lists job", any(x.job_id == j.job_id for x in get_jobs())))

    # Verify SQLite persistence survives clearing in-memory _ACTIVE cache
    jobs._ACTIVE.clear()
    persisted = get_job_status(j.job_id)
    results.append(("job persists in SQLite", persisted.status == "completed"))

    gate = threading.Event()

    def slow_plan(task: str) -> dict:
        gate.wait(timeout=2)
        return {"task": task, "final": "done"}

    with patch.object(jobs, "run_plan", side_effect=slow_plan):
        j2 = create_job(JobRequest(task="slow", mode="plan"))
        time.sleep(0.05)
        cancelled = cancel_job_route(j2.job_id)
        gate.set()
        time.sleep(0.05)

    results.append(("cancel marks job cancelled", cancelled.status == "cancelled"))

    try:
        get_job_status("missing-id")
        results.append(("unknown job raises 404", False))
    except HTTPException as e:
        results.append(("unknown job raises 404", e.status_code == 404))


if __name__ == "__main__":
    main()
