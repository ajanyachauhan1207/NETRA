"""Reusable Workflow Templates (built-ins + SQLite/PostgreSQL user templates)."""

import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from core.db import connect

DB_PATH = Path("memory") / "netra.db"

BUILTIN_TEMPLATES: list[dict] = [
    {
        "template_id": "builtin_dataset_audit",
        "name": "New Dataset Audit",
        "mode": "plan",
        "agents": ["data", "ml"],
        "task": "Inspect data.csv for missing values, duplicates, and outliers, generate a histogram chart, and train baseline classification models on target.",
        "builtin": True,
    },
    {
        "template_id": "builtin_pre_release",
        "name": "Pre-Release Security + Docker",
        "mode": "plan",
        "agents": ["security", "deploy"],
        "task": "Scan the project for secrets, risky AST patterns, and unpinned dependencies, then prepare a Dockerfile, docker-compose.yml, and CI workflow in workspace/deploy/.",
        "builtin": True,
    },
    {
        "template_id": "builtin_paper_to_code",
        "name": "Paper-to-Code Prototype",
        "mode": "plan",
        "agents": ["research", "code"],
        "task": "Research retrieval augmented generation chunking strategies with sources and implement a clean Python prototype with unit tests in workspace/.",
        "builtin": True,
    },
    {
        "template_id": "builtin_full_churn",
        "name": "Full ML + Release Pipeline",
        "mode": "plan",
        "agents": ["data", "ml", "security", "deploy"],
        "task": "Inspect data.csv, train and tune classification models on target, audit the project for security risks, and prepare deployment artifacts.",
        "builtin": True,
    },
]


@contextmanager
def _conn():
    with connect(DB_PATH) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS workflow_templates (
                template_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                mode TEXT NOT NULL,
                agents_json TEXT NOT NULL,
                task TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )
        yield db


def list_templates() -> list[dict]:
    """Return built-in plus user-saved workflow templates."""
    with _conn() as db:
        rows = db.execute(
            "SELECT template_id, name, mode, agents_json, task FROM workflow_templates ORDER BY created_at DESC"
        ).fetchall()
    custom = [
        {
            "template_id": r[0],
            "name": r[1],
            "mode": r[2],
            "agents": json.loads(r[3]),
            "task": r[4],
            "builtin": False,
        }
        for r in rows
    ]
    return list(BUILTIN_TEMPLATES) + custom


def save_template(name: str, task: str, mode: str = "plan", agents: list[str] | None = None) -> dict:
    """Save a custom reusable workflow template."""
    tid = f"tpl_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    ag_list = list(agents or [])
    with _conn() as db:
        db.execute(
            "INSERT INTO workflow_templates VALUES (?, ?, ?, ?, ?, ?)",
            (tid, name, mode, json.dumps(ag_list), task, now),
        )
    return {
        "template_id": tid,
        "name": name,
        "mode": mode,
        "agents": ag_list,
        "task": task,
        "builtin": False,
    }


def delete_template(template_id: str) -> bool:
    """Delete a user-saved workflow template (built-ins cannot be deleted)."""
    with _conn() as db:
        cur = db.execute(
            "DELETE FROM workflow_templates WHERE template_id = ?", (template_id,)
        )
        return cur.rowcount > 0
