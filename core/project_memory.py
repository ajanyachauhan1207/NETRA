"""Module 4: Persistent Project Intelligence, Checkpoints, Snapshots, and ADRs."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import threading
import uuid
from typing import Any

from core.db import connect

DB_PATH = Path("memory") / "netra.db"
_SCHEMA_READY = False
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def _conn():
    global _SCHEMA_READY
    with connect(DB_PATH) as db:
        if not _SCHEMA_READY:
            with _LOCK:
                if not _SCHEMA_READY:
                    db.execute(
                        """CREATE TABLE IF NOT EXISTS execution_checkpoints (
                            checkpoint_id TEXT PRIMARY KEY,
                            execution_id TEXT NOT NULL,
                            node_id TEXT NOT NULL,
                            agent_id TEXT NOT NULL,
                            state TEXT NOT NULL,
                            output TEXT NOT NULL,
                            artifacts_json TEXT NOT NULL,
                            updated_at TEXT NOT NULL
                        )"""
                    )
                    db.execute("CREATE INDEX IF NOT EXISTS idx_ckpt_exec ON execution_checkpoints(execution_id)")
                    db.execute(
                        """CREATE TABLE IF NOT EXISTS project_snapshots (
                            snapshot_id TEXT PRIMARY KEY,
                            project_id TEXT NOT NULL,
                            version INTEGER NOT NULL,
                            state_json TEXT NOT NULL,
                            created_at TEXT NOT NULL
                        )"""
                    )
                    db.execute(
                        """CREATE TABLE IF NOT EXISTS adrs (
                            adr_id TEXT PRIMARY KEY,
                            project_id TEXT NOT NULL,
                            title TEXT NOT NULL,
                            decision TEXT NOT NULL,
                            rationale TEXT NOT NULL,
                            created_at TEXT NOT NULL
                        )"""
                    )
                    _SCHEMA_READY = True
        yield db


class ProjectMemoryStore:
    """Authoritative SQLite/PostgreSQL store for execution checkpoints, snapshots, and ADRs."""

    def save_checkpoint(
        self,
        *,
        execution_id: str,
        node_id: str,
        agent_id: str,
        state: str,
        output: str,
        artifact_ids: list[str] | None = None,
    ) -> str:
        cid = f"{execution_id}:{node_id}"
        with _conn() as db:
            db.execute(
                """INSERT INTO execution_checkpoints
                (checkpoint_id, execution_id, node_id, agent_id, state, output, artifacts_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (checkpoint_id) DO UPDATE SET
                    state = EXCLUDED.state,
                    output = EXCLUDED.output,
                    artifacts_json = EXCLUDED.artifacts_json,
                    updated_at = EXCLUDED.updated_at""",
                (cid, execution_id, node_id, agent_id, state, output, json.dumps(artifact_ids or []), _now()),
            )
        return cid

    def load_checkpoints(self, execution_id: str) -> dict[str, dict[str, Any]]:
        with _conn() as db:
            rows = db.execute(
                "SELECT node_id, agent_id, state, output, artifacts_json, updated_at FROM execution_checkpoints WHERE execution_id = ?",
                (execution_id,),
            ).fetchall()
        out: dict[str, dict[str, Any]] = {}
        for r in rows:
            out[r[0]] = {
                "node_id": r[0],
                "agent_id": r[1],
                "state": r[2],
                "output": r[3],
                "artifact_ids": json.loads(r[4] or "[]"),
                "updated_at": r[5],
            }
        return out

    def save_snapshot(self, project_id: str, state: dict[str, Any]) -> dict[str, Any]:
        with _conn() as db:
            row = db.execute(
                "SELECT COALESCE(MAX(version), 0) FROM project_snapshots WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            ver = int(row[0] if row else 0) + 1
            sid = f"{project_id}:v{ver}"
            now = _now()
            db.execute(
                "INSERT INTO project_snapshots (snapshot_id, project_id, version, state_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (sid, project_id, ver, json.dumps(state, default=str), now),
            )
        return {"snapshot_id": sid, "project_id": project_id, "version": ver, "created_at": now}

    def latest_snapshot(self, project_id: str) -> dict[str, Any] | None:
        with _conn() as db:
            row = db.execute(
                "SELECT snapshot_id, version, state_json, created_at FROM project_snapshots WHERE project_id = ? ORDER BY version DESC LIMIT 1",
                (project_id,),
            ).fetchone()
        if not row:
            return None
        return {"snapshot_id": row[0], "project_id": project_id, "version": row[1], "state": json.loads(row[2]), "created_at": row[3]}

    def record_adr(self, project_id: str, title: str, decision: str, rationale: str) -> dict[str, Any]:
        adr_id = uuid.uuid4().hex[:10]
        now = _now()
        with _conn() as db:
            db.execute(
                "INSERT INTO adrs (adr_id, project_id, title, decision, rationale, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (adr_id, project_id, title, decision, rationale, now),
            )
        return {"adr_id": adr_id, "project_id": project_id, "title": title, "decision": decision, "rationale": rationale, "created_at": now}

    def list_adrs(self, project_id: str) -> list[dict[str, Any]]:
        with _conn() as db:
            rows = db.execute(
                "SELECT adr_id, title, decision, rationale, created_at FROM adrs WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [{"adr_id": r[0], "title": r[1], "decision": r[2], "rationale": r[3], "created_at": r[4]} for r in rows]


_DEFAULT_PROJECT_MEMORY = ProjectMemoryStore()


def get_project_memory() -> ProjectMemoryStore:
    return _DEFAULT_PROJECT_MEMORY
