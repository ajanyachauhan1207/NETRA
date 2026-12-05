"""Tools any agent can use. Docstrings guide the model."""

import ipaddress
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
from ddgs import DDGS

WORKSPACE = Path("workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)

_SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")


def _safe(path: str) -> Path:
    p = (WORKSPACE / path).resolve()
    if WORKSPACE not in p.parents:
        raise ValueError("Path outside workspace")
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
    """Run a Python file from the workspace. Returns stdout and stderr."""
    p = _safe(path)
    try:
        r = subprocess.run(
            [sys.executable, str(p)],
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
            timeout=20,
            env=_clean_env(),
        )
        return (
            f"exit={r.returncode}\n"
            f"stdout:\n{r.stdout[-2000:]}\n"
            f"stderr:\n{r.stderr[-2000:]}"
        )
    except subprocess.TimeoutExpired:
        return "Error: timed out after 20s"