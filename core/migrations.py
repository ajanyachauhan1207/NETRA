"""Versioned schema migrations supporting both SQLite and PostgreSQL."""

from datetime import datetime, timezone
from pathlib import Path

from core.db import connect

MIGRATIONS: list[tuple[int, str, list[str]]] = [
    (
        1,
        "001_initial_tables",
        [
            """CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                agent TEXT NOT NULL,
                tool TEXT NOT NULL,
                args_json TEXT NOT NULL,
                reason TEXT NOT NULL,
                task TEXT NOT NULL,
                status TEXT NOT NULL,
                note TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                task TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                result_json TEXT,
                error TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                source TEXT NOT NULL,
                text TEXT NOT NULL,
                created REAL NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS audit_log (
                audit_id TEXT PRIMARY KEY,
                principal TEXT NOT NULL,
                role TEXT NOT NULL,
                action TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
        ],
    ),
    (
        2,
        "002_indexes",
        [
            "CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals(status)",
            "CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_chunks_kind ON chunks(kind)",
            "CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_log(created_at)",
        ],
    ),
]


def _ensure_migrations_table(db) -> None:
    db.execute(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )"""
    )


def run_migrations(db_path: Path | None = None) -> list[str]:
    """Apply any pending schema migrations in version order."""
    applied_now: list[str] = []
    with connect(db_path) as db:
        _ensure_migrations_table(db)
        rows = db.execute("SELECT version FROM schema_migrations").fetchall()
        done = {int(r[0]) for r in rows}
        for ver, name, stmts in MIGRATIONS:
            if ver in done:
                continue
            for sql in stmts:
                db.execute(sql)
            db.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (ver, name, datetime.now(timezone.utc).isoformat()),
            )
            applied_now.append(name)
    return applied_now


def migration_status(db_path: Path | None = None) -> dict:
    """Return applied and pending migrations."""
    with connect(db_path) as db:
        _ensure_migrations_table(db)
        rows = db.execute(
            "SELECT version, name, applied_at FROM schema_migrations ORDER BY version ASC"
        ).fetchall()
    applied = [{"version": int(r[0]), "name": r[1], "applied_at": r[2]} for r in rows]
    done = {a["version"] for a in applied}
    pending = [{"version": v, "name": n} for v, n, _ in MIGRATIONS if v not in done]
    return {"applied": applied, "pending": pending}
