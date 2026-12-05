"""Tools any agent can use. Docstrings guide the model."""

import re
import subprocess
import sys
from pathlib import Path
import time

import httpx
from ddgs import DDGS

WORKSPACE = Path("workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)


def _safe(path: str) -> Path:
    p = (WORKSPACE / path).resolve()
    if WORKSPACE not in p.parents:
        raise ValueError("Path outside workspace")
    return p


def web_search(query: str) -> str:
    """Search the web. Returns top results with title, url, snippet."""
    for attempt in range(3):
        try:
            rows = list(DDGS().text(query, max_results=5))
            if rows:
                return "\n\n".join(
                    f"{r['title']}\n{r['href']}\n{r['body']}" for r in rows
                )
        except Exception:
            pass
        time.sleep(1.5 * (attempt + 1))
    return "Search failed after retries. Try a different query."


def fetch_page(url: str) -> str:
    """Fetch a web page and return its main plain text (first 8000 chars)."""
    headers = {"User-Agent": "NETRA-Research/0.1 (student project)"}
    try:
        r = httpx.get(url, headers=headers, timeout=15, follow_redirects=True)
        r.raise_for_status()
        html = re.sub(
            r"<(script|style|nav|header|footer|aside|noscript)\b.*?</\1>",
            " ",
            r.text,
            flags=re.S | re.I,
        )
        text = re.sub(r"<[^>]+>", " ", html)
        return re.sub(r"\s+", " ", text).strip()[:8000]
    except Exception as e:
        return f"Fetch error: {e}"


def write_file(path: str, content: str) -> str:
    """Write a file inside the workspace folder."""
    p = _safe(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Wrote {path}"


def read_file(path: str) -> str:
    """Read a file from the workspace folder."""
    return _safe(path).read_text(encoding="utf-8")[:6000]


def list_files() -> str:
    """List all files in the workspace folder."""
    files = [
        str(f.relative_to(WORKSPACE))
        for f in WORKSPACE.rglob("*")
        if f.is_file()
    ]
    return "\n".join(files) or "Workspace empty."


def run_python(path: str) -> str:
    """Run a Python file from the workspace. Returns stdout and stderr."""
    p = _safe(path)
    try:
        r = subprocess.run(
            [sys.executable, str(p)],
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
            timeout=20,
        )
        return (
            f"exit={r.returncode}\n"
            f"stdout:\n{r.stdout[-2000:]}\n"
            f"stderr:\n{r.stderr[-2000:]}"
        )
    except subprocess.TimeoutExpired:
        return "Error: timed out after 20s"