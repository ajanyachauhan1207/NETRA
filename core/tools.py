"""Tools any agent can use. Docstrings guide the model."""

import ipaddress
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
from ddgs import DDGS

from core.config import get_settings

WORKSPACE = Path("workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)

_SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")


def _safe(path: str) -> Path:
    p = (WORKSPACE / path).resolve()
    if WORKSPACE not in p.parents:
        raise ValueError("Path outside workspace")
    return p


def project_workspace(project_id: str | None = None) -> Path:
    """Return workspace root or a sanitized per-project subdirectory."""
    if not project_id:
        return WORKSPACE
    clean = re.sub(r"[^A-Za-z0-9_-]", "", project_id)[:40]
    if not clean:
        raise ValueError("Invalid project_id")
    p = _safe(f"projects/{clean}")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _clean_env() -> dict[str, str]:
    """Environment for child processes, minus anything that looks secret."""
    return {
        k: v
        for k, v in os.environ.items()
        if not any(w in k.upper() for w in _SECRET_WORDS)
    }


def _is_public_url(url: str) -> bool:
    """True only for http(s) URLs that resolve to public addresses."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        infos = socket.getaddrinfo(p.hostname, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return False
    return True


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
    """Fetch a public web page and return its main plain text (first 8000 chars)."""
    headers = {"User-Agent": "NETRA-Research/0.1 (student project)"}
    try:
        for _ in range(4):
            if not _is_public_url(url):
                return "Fetch error: blocked, not a public http(s) URL"
            r = httpx.get(url, headers=headers, timeout=15, follow_redirects=False)
            if r.is_redirect and r.headers.get("location"):
                url = str(httpx.URL(url).join(r.headers["location"]))
                continue
            r.raise_for_status()
            html = re.sub(
                r"<(script|style|nav|header|footer|aside|noscript)\b.*?</\1>",
                " ",
                r.text,
                flags=re.S | re.I,
            )
            text = re.sub(r"<[^>]+>", " ", html)
            return re.sub(r"\s+", " ", text).strip()[:8000]
        return "Fetch error: too many redirects"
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
    """Run a Python file from the workspace (in Docker when NETRA_DOCKER_SANDBOX=1,
    else a secret-stripped subprocess). Returns stdout and stderr."""
    p = _safe(path)
    cfg = get_settings()
    if cfg.docker_sandbox:
        if not shutil.which("docker"):
            return "Error: NETRA_DOCKER_SANDBOX is enabled but docker CLI is not installed"
        rel = str(p.relative_to(WORKSPACE)).replace("\\", "/")
        cmd = [
            "docker",
            "run",
            "--rm",
            "--network=none",
            "--memory=256m",
            "--cpus=0.5",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m",
            "-v",
            f"{WORKSPACE}:/workspace:rw",
            "-w",
            "/workspace",
            cfg.sandbox_image,
            "python",
            rel,
        ]
        env = None
    else:
        cmd = [sys.executable, str(p)]
        env = _clean_env()

    try:
        r = subprocess.run(
            cmd,
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        return (
            f"exit={r.returncode}\n"
            f"stdout:\n{r.stdout[-2000:]}\n"
            f"stderr:\n{r.stderr[-2000:]}"
        )
    except subprocess.TimeoutExpired:
        return "Error: timed out after 20s"


def edit_workspace_file(path: str, target: str, replacement: str) -> str:
    """Replace an exact target snippet inside a workspace file."""
    p = _safe(path)
    if not p.is_file():
        return f"Error: file not found: {path}"
    text = p.read_text(encoding="utf-8")
    if target not in text:
        return f"Error: target snippet not found in {path}"
    p.write_text(text.replace(target, replacement, 1), encoding="utf-8")
    return f"Edited {path}"


def search_workspace(pattern: str, path: str = ".") -> str:
    """Search files in workspace for a regex pattern. Returns matching lines."""
    base = WORKSPACE if path in ("", ".") else _safe(path)
    try:
        rx = re.compile(pattern, re.I)
    except re.error as e:
        return f"Error: invalid regex: {e}"
    hits = []
    targets = [base] if base.is_file() else sorted(base.rglob("*"))
    for f in targets:
        if not f.is_file():
            continue
        try:
            for n, line in enumerate(
                f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1
            ):
                if rx.search(line):
                    rel = str(f.relative_to(WORKSPACE)).replace("\\", "/")
                    hits.append(f"{rel}:{n}: {line.strip()[:160]}")
                    if len(hits) >= 40:
                        return "\n".join(hits)
        except OSError:
            continue
    return "\n".join(hits) or "No matches found."


def search_arxiv(query: str, max_results: int = 5) -> str:
    """Search arXiv papers by keyword. Returns title, authors, date, URL, and abstract."""
    import xml.etree.ElementTree as ET

    n = max(1, min(int(max_results), 10))
    try:
        r = httpx.get(
            "https://export.arxiv.org/api/query",
            params={"search_query": f"all:{query}", "start": 0, "max_results": n},
            timeout=15,
        )
        r.raise_for_status()
        root = ET.fromstring(r.text)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        entries = []
        for e in root.findall("a:entry", ns):
            title = " ".join((e.findtext("a:title", "", ns) or "").split())
            summary = " ".join((e.findtext("a:summary", "", ns) or "").split())[:500]
            url = (e.findtext("a:id", "", ns) or "").strip()
            pub = (e.findtext("a:published", "", ns) or "")[:10]
            authors = [
                a.findtext("a:name", "", ns)
                for a in e.findall("a:author", ns)[:3]
            ]
            entries.append(
                f"{title} ({pub})\nAuthors: {', '.join(authors)}\n{url}\n{summary}"
            )
        return "\n\n".join(entries) or "No arXiv papers found."
    except Exception as e:
        return f"Search error: {e}"