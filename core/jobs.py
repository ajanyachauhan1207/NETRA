"""Bounded background job queue with SQLite/PostgreSQL persistence and cancellation."""

import json
import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from core.db import connect
from core.orchestrator import run_task
from core.planner import run_plan
from core.trace import progress_listener

DB_PATH = Path("memory") / "netra.db"
_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="netra-job")
_SCHEMA_READY = False
_SCHEMA_LOCK = threading.Lock()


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
    events: list[dict] = field(default_factory=list, repr=False)
    cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)
    future: Future | None = field(default=None, repr=False)


_ACTIVE: dict[str, JobRecord] = {}
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def _conn():
    global _SCHEMA_READY
    with connect(DB_PATH) as db:
        if not _SCHEMA_READY:
            with _SCHEMA_LOCK:
                if not _SCHEMA_READY:
                    db.execute(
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
                    db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at DESC)")
                    db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
                    _SCHEMA_READY = True
        yield db


def _save(rec: JobRecord) -> None:
    with _conn() as con:
        con.execute(
            """INSERT INTO jobs
            (job_id, mode, task, status, created_at, finished_at, result_json, error)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (job_id) DO UPDATE SET
                status = EXCLUDED.status,
                finished_at = EXCLUDED.finished_at,
                result_json = EXCLUDED.result_json,
                error = EXCLUDED.error""",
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
    def _on_event(kind: str, data: dict) -> None:
        with _LOCK:
            rec.events.append({"kind": kind, "time": _now(), **data})

    try:
        with progress_listener(_on_event):
            if rec.mode == "task":
                out = run_task(rec.task, require_approval=require_approval).model_dump()
            else:
                out = run_plan(rec.task)
        if rec.status == "paused":
            pass
        elif rec.cancel_event.is_set():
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
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
        ).fetchone()
    return _row_to_job(row) if row else None


def list_jobs(limit: int = 20) -> list[JobRecord]:
    with _conn() as con:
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
    elif rec.status in ("queued", "running", "paused"):
        rec.status = "cancelled"
        rec.finished_at = _now()
    _save(rec)
    return rec


def pause_job(job_id: str) -> JobRecord:
    """Pause a queued or running job while preserving persistent checkpoints."""
    rec = get_job(job_id)
    if rec is None:
        raise KeyError(f"Unknown job_id: {job_id}")
    rec.cancel_event.set()
    if rec.status in ("queued", "running"):
        rec.status = "paused"
        _save(rec)
    return rec


def resume_job(job_id: str, require_approval: bool = False) -> JobRecord:
    """Resume a paused or interrupted job from its persisted state/checkpoints."""
    rec = get_job(job_id)
    if rec is None:
        raise KeyError(f"Unknown job_id: {job_id}")
    if rec.status == "completed":
        return rec
    rec.cancel_event.clear()
    rec.status = "queued"
    rec.finished_at = ""
    _save(rec)
    with _LOCK:
        _ACTIVE[job_id] = rec
    rec.future = _EXECUTOR.submit(_execute, rec, require_approval)
    return rec


def clear_jobs() -> None:
    """Delete all stored jobs (for tests)."""
    with _LOCK:
        _ACTIVE.clear()
    with _conn() as con:
        con.execute("DELETE FROM jobs")
