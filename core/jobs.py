"""Bounded background job queue with SQLite persistence and cancellation."""

import json
import sqlite3
import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from core.orchestrator import run_task
from core.planner import run_plan

DB_PATH = Path("memory") / "netra.db"
_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="netra-job")


@dataclass
class JobRecord:
    job_id: str
    mode: str
    task: str
    status: str = "queued"  # queued | running | completed | failed | cancelled
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    finished_at: str = ""
    result: dict | None = None
    error: str = ""
    cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)
    future: Future | None = field(default=None, repr=False)


_ACTIVE: dict[str, JobRecord] = {}
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            mode TEXT NOT NULL,
            task TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            finished_at TEXT NOT NULL,
            result_json TEXT,
            error TEXT NOT NULL
        )"""
    )
    return con


def _save(rec: JobRecord) -> None:
    with closing(_conn()) as con, con:
        con.execute(
            """INSERT OR REPLACE INTO jobs
            (job_id, mode, task, status, created_at, finished_at, result_json, error)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                rec.job_id,
                rec.mode,
                rec.task,
                rec.status,
                rec.created_at,
                rec.finished_at,
                json.dumps(rec.result, default=str) if rec.result is not None else None,
                rec.error,
            ),
        )


def _row_to_job(row: tuple) -> JobRecord:
    return JobRecord(
        job_id=row[0],
        mode=row[1],
        task=row[2],
        status=row[3],
        created_at=row[4],
        finished_at=row[5],
        result=json.loads(row[6]) if row[6] else None,
        error=row[7],
    )


def _execute(rec: JobRecord, require_approval: bool) -> None:
    if rec.cancel_event.is_set():
        rec.status = "cancelled"
        rec.finished_at = _now()
        _save(rec)
        return
    rec.status = "running"
    _save(rec)
    try:
        if rec.mode == "task":
            out = run_task(rec.task, require_approval=require_approval).model_dump()
        else:
            out = run_plan(rec.task)
        if rec.cancel_event.is_set():
            rec.status = "cancelled"
        else:
            rec.result = out
            rec.status = "completed"
    except Exception as e:
        rec.error = str(e)
        rec.status = "failed"
    finally:
        rec.finished_at = _now()
        _save(rec)


def submit_job(
    task: str, mode: str = "plan", require_approval: bool = False
) -> JobRecord:
    """Queue a task or plan for background execution."""
    jid = uuid.uuid4().hex[:12]
    rec = JobRecord(job_id=jid, mode=mode, task=task)
    _save(rec)
    with _LOCK:
        _ACTIVE[jid] = rec
    rec.future = _EXECUTOR.submit(_execute, rec, require_approval)
    return rec


def get_job(job_id: str) -> JobRecord | None:
    with _LOCK:
        if job_id in _ACTIVE:
            return _ACTIVE[job_id]
    with closing(_conn()) as con:
        row = con.execute(
            "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
        ).fetchone()
    return _row_to_job(row) if row else None


def list_jobs(limit: int = 20) -> list[JobRecord]:
    with closing(_conn()) as con:
        rows = con.execute(
            "SELECT * FROM jobs ORDER BY created_at ASC"
        ).fetchall()
    return [_row_to_job(r) for r in rows[-limit:]]


def cancel_job(job_id: str) -> JobRecord:
    """Cancel a queued or running job."""
    with _LOCK:
        rec = _ACTIVE.get(job_id)
    if rec is None:
        rec = get_job(job_id)
        if rec is None:
            raise KeyError(f"Unknown job_id: {job_id}")
    rec.cancel_event.set()
    if rec.future and rec.future.cancel():
        rec.status = "cancelled"
        rec.finished_at = _now()
    elif rec.status in ("queued", "running"):
        rec.status = "cancelled"
        rec.finished_at = _now()
    _save(rec)
    return rec


def clear_jobs() -> None:
    """Delete all stored jobs (for tests)."""
    with _LOCK:
        _ACTIVE.clear()
    with closing(_conn()) as con, con:
        con.execute("DELETE FROM jobs")
