"""Deployment tools: Dockerfiles, env templates, health checks, and log diagnostics."""

import json
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx

from core.tools import _safe

ROOT = Path(".").resolve()
_SAFE_ENTRYPOINT = re.compile(r"^[A-Za-z0-9_.:-]+$")


def prepare_dockerfile(
    entrypoint: str = "api.main:app",
    port: int = 8000,
    output_path: str = "deploy/Dockerfile",
) -> str:
    """Write a reproducible Dockerfile and .dockerignore inside workspace/."""
    if not _SAFE_ENTRYPOINT.match(entrypoint):
        return "Error: invalid ASGI entrypoint format"
    if not (1024 <= int(port) <= 65535):
        return "Error: port must be between 1024 and 65535"

    dest = _safe(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dockerfile = (
        "FROM python:3.12-slim\n"
        "WORKDIR /app\n"
        "ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1\n"
        "COPY requirements.txt .\n"
        "RUN pip install --no-cache-dir -r requirements.txt\n"
        "COPY . .\n"
        f"EXPOSE {int(port)}\n"
        f'CMD ["uvicorn", "{entrypoint}", "--host", "0.0.0.0", "--port", "{int(port)}"]\n'
    )
    dest.write_text(dockerfile, encoding="utf-8")

    ignore_path = dest.parent / ".dockerignore"
    ignore_path.write_text(
        ".git\n.venv\n__pycache__\n*.pyc\n.env\nlogs/\nmemory/\nworkspace/\n",
        encoding="utf-8",
    )
    return json.dumps(
        {
            "dockerfile": output_path,
            "dockerignore": str(ignore_path.name),
            "port": int(port),
            "entrypoint": entrypoint,
        }
    )


def prepare_env_template(output_path: str = "deploy/.env.example") -> str:
    """Create a .env.example template in workspace/ from .env key names only."""
    env_file = ROOT / ".env"
    keys: list[str] = []
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            keys.append(s.split("=", 1)[0].strip())
    if not keys:
        keys = ["GEMINI_API_KEY"]

    dest = _safe(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(f"{k}=<set-{k.lower()}>" for k in keys) + "\n"
    dest.write_text(content, encoding="utf-8")
    return json.dumps({"output_file": output_path, "keys": keys})


def prepare_ci_workflow(output_path: str = "deploy/ci.yml") -> str:
    """Write a GitHub Actions CI workflow template inside workspace/."""
    dest = _safe(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    yml = (
        "name: NETRA CI\n"
        "on: [push, pull_request]\n"
        "jobs:\n"
        "  test:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - uses: actions/setup-python@v5\n"
        "        with:\n"
        "          python-version: '3.12'\n"
        "      - run: pip install -r requirements.txt\n"
        "      - run: python -m evals.run_all\n"
    )
    dest.write_text(yml, encoding="utf-8")
    return json.dumps({"output_file": output_path, "ci_provider": "github_actions"})


def prepare_compose(
    service_name: str = "netra-api",
    port: int = 8000,
    output_path: str = "deploy/docker-compose.yml",
) -> str:
    """Write a docker-compose.yml template inside workspace/."""
    if not re.match(r"^[a-zA-Z0-9_-]+$", service_name):
        return "Error: invalid service name"
    if not (1024 <= int(port) <= 65535):
        return "Error: port must be between 1024 and 65535"
    dest = _safe(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    yml = (
        "services:\n"
        f"  {service_name}:\n"
        "    build: .\n"
        "    ports:\n"
        f'      - "{int(port)}:{int(port)}"\n'
        "    env_file:\n"
        "      - .env\n"
        "    restart: unless-stopped\n"
    )
    dest.write_text(yml, encoding="utf-8")
    return json.dumps({"output_file": output_path, "service": service_name, "port": int(port)})


def read_run_logs(limit: int = 20) -> str:
    """Read recent execution records from logs/runs.jsonl for diagnostics."""
    log_file = ROOT / "logs" / "runs.jsonl"
    if not log_file.is_file():
        return json.dumps({"entries": [], "count": 0, "note": "logs/runs.jsonl not found"})

    lines = log_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    recent = lines[-max(1, min(int(limit), 100)) :]
    entries = []
    errors = 0
    for line in recent:
        try:
            rec = json.loads(line)
            if rec.get("tool_errors", 0) > 0 or str(rec.get("answer", "")).startswith("Stopped:"):
                errors += 1
            entries.append(
                {
                    "agent": rec.get("agent"),
                    "seconds": rec.get("seconds"),
                    "tokens": rec.get("tokens"),
                    "tool_errors": rec.get("tool_errors"),
                    "task": str(rec.get("task", ""))[:120],
                }
            )
        except json.JSONDecodeError:
            continue
    return json.dumps({"count": len(entries), "runs_with_errors": errors, "entries": entries})


def check_health(url: str = "") -> str:
    """Check a local service health endpoint (localhost / 127.0.0.1 only)."""
    target = url or "http://127.0.0.1:8000/health"
    p = urlparse(target)
    if p.scheme not in ("http", "https") or p.hostname not in ("127.0.0.1", "localhost"):
        return "Error: health checks are restricted to localhost / 127.0.0.1"
    try:
        r = httpx.get(target, timeout=5)
        return json.dumps(
            {"url": target, "status_code": r.status_code, "body": r.text[:500]}
        )
    except Exception as e:
        return f"Health check failed: {e}"
