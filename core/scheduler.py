"""Automation & Scheduler (SQLite/PostgreSQL-backed recurring task definitions)."""

import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from core.db import connect
from core.jobs import submit_job

DB_PATH = Path("memory") / "netra.db"


@contextmanager
def _conn():
    with connect(DB_PATH) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS schedules (
                schedule_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                task TEXT NOT NULL,
                mode TEXT NOT NULL,
                cron TEXT NOT NULL,
                last_run_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )
        yield db


def create_schedule(name: str, task: str, mode: str = "plan", cron: str = "daily") -> dict:
    """Save a reusable/scheduled automation task."""
    sid = uuid.uuid4().hex[:10]
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as db:
        db.execute(
            "INSERT INTO schedules VALUES (?, ?, ?, ?, ?, ?, ?)",
            (sid, name, task, mode, cron, "", now),
        )
    return {
        "schedule_id": sid,
        "name": name,
        "task": task,
        "mode": mode,
        "cron": cron,
        "last_run_at": "",
        "created_at": now,
    }


def list_schedules() -> list[dict]:
    """Return all saved schedules."""
    with _conn() as db:
        rows = db.execute(
            "SELECT schedule_id, name, task, mode, cron, last_run_at, created_at "
            "FROM schedules ORDER BY created_at DESC"
        ).fetchall()
    return [
        {
            "schedule_id": r[0],
            "name": r[1],
            "task": r[2],
            "mode": r[3],
            "cron": r[4],
            "last_run_at": r[5],
            "created_at": r[6],
        }
        for r in rows
    ]


def trigger_schedule(schedule_id: str) -> dict:
    """Run a saved schedule immediately as a background job."""
    with _conn() as db:
        row = db.execute(
            "SELECT schedule_id, name, task, mode FROM schedules WHERE schedule_id = ?",
            (schedule_id,),
        ).fetchone()
        if not row:
            raise KeyError(f"Unknown schedule_id: {schedule_id}")
        now = datetime.now(timezone.utc).isoformat()
        db.execute(
            "UPDATE schedules SET last_run_at = ? WHERE schedule_id = ?",
            (now, schedule_id),
        )
    job = submit_job(row[2], mode=row[3])
    return {"schedule_id": schedule_id, "job_id": job.job_id, "status": job.status}


def delete_schedule(schedule_id: str) -> bool:
    """Delete a saved schedule."""
    with _conn() as db:
        cur = db.execute(
            "DELETE FROM schedules WHERE schedule_id = ?", (schedule_id,)
        )
        return cur.rowcount > 0
