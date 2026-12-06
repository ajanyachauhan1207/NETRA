"""Platform-level security policies and SQLite/PostgreSQL approval checkpoints."""

import json
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from core.db import connect

DB_PATH = Path("memory") / "netra.db"

SENSITIVE_TOOLS: dict[str, str] = {
    "write_file": "Writes or overwrites a file in the workspace",
    "edit_workspace_file": "Edits a file in the workspace",
    "run_python": "Executes Python code in a subprocess",
    "clean_dataset": "Writes a modified CSV file to the workspace",
    "engineer_features": "Writes a feature-engineered CSV to the workspace",
    "generate_chart": "Writes a PNG chart image to the workspace",
    "train_and_compare": "Trains ML models and writes best_model.joblib",
    "tune_best_model": "Tunes ML hyperparameters and writes best_model.joblib",
    "predict_with_model": "Runs batch predictions and writes predictions.csv",
    "prepare_dockerfile": "Writes Dockerfile and .dockerignore to the workspace",
    "prepare_compose": "Writes docker-compose.yml to the workspace",
    "prepare_env_template": "Writes .env.example to the workspace",
    "prepare_ci_workflow": "Writes GitHub Actions CI workflow YAML to the workspace",
}


@dataclass
class ApprovalRecord:
    approval_id: str
    agent: str
    tool: str
    args: dict
    reason: str
    task: str
    status: str = "pending"  # pending | approved | denied
    note: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@contextmanager
def _conn():
    with connect(DB_PATH) as db:
        db.execute(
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
            )"""
        )
        yield db


def _row_to_record(row: tuple) -> ApprovalRecord:
    return ApprovalRecord(
        approval_id=row[0],
        agent=row[1],
        tool=row[2],
        args=json.loads(row[3]),
        reason=row[4],
        task=row[5],
        status=row[6],
        note=row[7],
        created_at=row[8],
    )


def requires_approval(tool_name: str) -> bool:
    """Return True if the tool has side effects or requires human approval."""
    return tool_name in SENSITIVE_TOOLS


def approval_reason(tool_name: str) -> str:
    """Return a human-readable explanation for why approval is required."""
    return SENSITIVE_TOOLS.get(tool_name, "Sensitive or state-changing action")


def create_approval(
    agent: str, tool: str, args: dict, task: str
) -> ApprovalRecord:
    """Create and persist a pending approval request."""
    aid = uuid.uuid4().hex[:12]
    rec = ApprovalRecord(
        approval_id=aid,
        agent=agent,
        tool=tool,
        args=args,
        reason=approval_reason(tool),
        task=task,
    )
    with _conn() as con:
        con.execute(
            "INSERT INTO approvals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                rec.approval_id,
                rec.agent,
                rec.tool,
                json.dumps(rec.args, default=str),
                rec.reason,
                rec.task,
                rec.status,
                rec.note,
                rec.created_at,
            ),
        )
    return rec


def get_approval(approval_id: str) -> ApprovalRecord | None:
    """Retrieve an approval record by ID."""
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)
        ).fetchone()
    return _row_to_record(row) if row else None


def list_approvals(status: str | None = None) -> list[ApprovalRecord]:
    """List stored approval records, optionally filtered by status."""
    with _conn() as con:
        if status:
            rows = con.execute(
                "SELECT * FROM approvals WHERE status = ? ORDER BY created_at DESC",
                (status,),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM approvals ORDER BY created_at DESC"
            ).fetchall()
    return [_row_to_record(r) for r in rows]


def decide_approval(
    approval_id: str, approved: bool, note: str = ""
) -> ApprovalRecord:
    """Approve or deny a pending approval request."""
    status = "approved" if approved else "denied"
    with _conn() as con:
        cur = con.execute(
            "UPDATE approvals SET status = ?, note = ? WHERE approval_id = ?",
            (status, note, approval_id),
        )
        if cur.rowcount == 0:
            raise KeyError(f"Unknown approval_id: {approval_id}")
    rec = get_approval(approval_id)
    assert rec is not None
    return rec


def clear_approvals() -> None:
    """Delete all stored approvals (for tests)."""
    with _conn() as con:
        con.execute("DELETE FROM approvals")
