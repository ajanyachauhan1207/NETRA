"""Multi-user Role-Based Access Control (RBAC) and audit logging."""

import json
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Header, HTTPException

from core.config import get_settings
from core.db import connect

ROLE_RANK: dict[str, int] = {"viewer": 1, "runner": 2, "admin": 3}
DB_PATH: Path | None = None


def _parse_rbac(raw: str) -> dict[str, tuple[str, str]]:
    """Parse NETRA_RBAC_KEYS JSON into {token: (principal, role)}."""
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, tuple[str, str]] = {}
    for tok, val in data.items():
        if isinstance(val, str) and val in ROLE_RANK:
            out[str(tok)] = (f"{val}_user", val)
        elif isinstance(val, dict):
            role = str(val.get("role", ""))
            user = str(val.get("user") or f"{role}_user")
            if role in ROLE_RANK:
                out[str(tok)] = (user, role)
    return out


def resolve_principal(token: str | None) -> tuple[str, str] | None:
    """Resolve a bearer/header token to (principal, role), or None if invalid."""
    cfg = get_settings()
    rbac = _parse_rbac(cfg.rbac_keys)
    if token:
        for key, (user, role) in rbac.items():
            if secrets.compare_digest(token, key):
                return user, role
        if cfg.api_key and secrets.compare_digest(token, cfg.api_key):
            return "api_key", "admin"
    return None


def require_role(min_role: str):
    """FastAPI dependency enforcing viewer < runner < admin when auth is configured."""
    if min_role not in ROLE_RANK:
        raise ValueError(f"Unknown role: {min_role}")

    def _dep(
        x_api_key: str | None = Header(default=None),
        authorization: str | None = Header(default=None),
    ) -> tuple[str, str]:
        cfg = get_settings()
        if not cfg.api_key and not cfg.rbac_keys:
            if cfg.env == "production":
                raise HTTPException(
                    status_code=503,
                    detail="Authentication keys required when NETRA_ENV=production",
                )
            return "local", "admin"
        token = x_api_key
        if not token and authorization and authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        resolved = resolve_principal(token)
        if resolved is None:
            raise HTTPException(status_code=401, detail="Invalid or missing API key")
        principal, role = resolved
        if ROLE_RANK[role] < ROLE_RANK[min_role]:
            raise HTTPException(
                status_code=403,
                detail=f"Role '{role}' lacks required '{min_role}' permission",
            )
        return principal, role

    return _dep


def record_audit(
    principal: str,
    role: str,
    action: str,
    detail: str = "",
    db_path: Path | None = None,
) -> None:
    """Persist an RBAC audit log entry."""
    try:
        with connect(db_path or DB_PATH) as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS audit_log (
                    audit_id TEXT PRIMARY KEY,
                    principal TEXT NOT NULL,
                    role TEXT NOT NULL,
                    action TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )
            db.execute(
                "INSERT INTO audit_log VALUES (?, ?, ?, ?, ?, ?)",
                (
                    uuid.uuid4().hex[:12],
                    principal,
                    role,
                    action,
                    detail[:300],
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
    except Exception:
        pass


def list_audit(limit: int = 100, db_path: Path | None = None) -> list[dict]:
    """Return recent RBAC audit log entries."""
    with connect(db_path or DB_PATH) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS audit_log (
                audit_id TEXT PRIMARY KEY,
                principal TEXT NOT NULL,
                role TEXT NOT NULL,
                action TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )
        rows = db.execute(
            "SELECT audit_id, principal, role, action, detail, created_at "
            "FROM audit_log ORDER BY created_at DESC LIMIT ?",
            (max(1, min(int(limit), 500)),),
        ).fetchall()
    return [
        {
            "audit_id": r[0],
            "principal": r[1],
            "role": r[2],
            "action": r[3],
            "detail": r[4],
            "created_at": r[5],
        }
        for r in rows
    ]
