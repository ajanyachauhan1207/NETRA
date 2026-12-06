"""Security tools: scan secrets, risky code, dependencies, agent permissions."""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(".").resolve()
SKIP_DIRS = {".venv", ".git", "__pycache__", "node_modules", "workspace", "logs"}
TEXT_SUFFIXES = {
    ".py", ".txt", ".md", ".mdc", ".json", ".yml", ".yaml", ".toml", ".cfg", ".ini",
}

SECRET_PATTERNS = {
    "Google API key": r"AIza[0-9A-Za-z_\-]{35}",
    "OpenAI-style key": r"sk-[A-Za-z0-9]{20,}",
    "AWS access key": r"AKIA[0-9A-Z]{16}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{36,}",
    "Private key block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "Hardcoded secret": (
        r"(?i)(api[_-]?key|secret|password|token)\s*[=:]\s*['\"][^'\"\s]{8,}['\"]"
    ),
}

CODE_RULES = [
    ("high", "eval/exec call", r"\b(eval|exec)\s*\("),
    ("high", "subprocess with shell=True", r"shell\s*=\s*True"),
    ("high", "os.system call", r"\bos\.system\s*\("),
    ("high", "unsafe pickle load", r"\bpickle\.loads?\s*\("),
    ("medium", "joblib.load deserializes files", r"\bjoblib\.load\s*\("),
    ("medium", "yaml.load without a Loader", r"\byaml\.load\s*\((?!.*Loader)"),
    ("medium", "TLS verification disabled", r"verify\s*=\s*False"),
    ("medium", "debug mode enabled", r"\bdebug\s*=\s*True"),
    ("medium", "SQL built from a string", r"(?i)execute\s*\(\s*f[\"']"),
    ("low", "bare except hides errors", r"^\s*except\s*:"),
]

INGEST_TOOLS = {"web_search", "fetch_page"}
SIDE_EFFECT_TOOLS = {"write_file", "run_python"}


def _resolve(path: str) -> Path:
    p = (ROOT / path).resolve()
    if p != ROOT and ROOT not in p.parents:
        raise ValueError("Path outside project")
    return p


def _iter_files(base: Path, suffixes: set[str] | None = None):
    for f in base.rglob("*"):
        if not f.is_file() or f.name == "sec_tools.py":
            continue
        if set(f.relative_to(base).parts) & SKIP_DIRS:
            continue
        if suffixes and f.suffix not in suffixes:
            continue
        yield f


def _mask(value: str) -> str:
    return f"{value[:4]}... ({len(value)} chars)"


def _git(*args: str) -> tuple[int, str]:
    r = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10
    )
    return r.returncode, r.stdout.strip()


def _env_status() -> dict:
    env = ROOT / ".env"
    if not env.exists():
        return {"exists": False}
    gi = ROOT / ".gitignore"
    lines = []
    if gi.exists():
        lines = [x.strip() for x in gi.read_text(encoding="utf-8").splitlines()]
    status: dict = {
        "exists": True,
        "gitignored": any(x in (".env", "/.env", ".env*") for x in lines),
    }
    try:
        code, tracked = _git("ls-files", ".env")
        if code != 0:
            status["git_check"] = "not a git repository"
            return status
        _, history = _git("log", "--all", "--oneline", "--", ".env")
        status["tracked_by_git"] = bool(tracked)
        status["in_git_history"] = bool(history)
    except (OSError, subprocess.TimeoutExpired):
        status["git_check"] = "git unavailable"
    return status


def scan_secrets(path: str = ".") -> str:
    """Find exposed credentials in project files (values are masked) and
    check how the .env file is handled by git."""
    base = _resolve(path)
    findings = []
    for f in _iter_files(base, TEXT_SUFFIXES):
        text = f.read_text(encoding="utf-8", errors="ignore")
        for n, line in enumerate(text.splitlines(), 1):
            for label, pat in SECRET_PATTERNS.items():
                m = re.search(pat, line)
                if m:
                    findings.append(
                        {
                            "file": str(f.relative_to(ROOT)),
                            "line": n,
                            "type": label,
                            "preview": _mask(m.group(0)),
                        }
                    )
    return json.dumps(
        {"findings": findings[:50], "count": len(findings), "env_file": _env_status()}
    )


def scan_code(path: str = ".") -> str:
    """Scan Python files for risky patterns: eval/exec, shell=True,
    pickle, disabled TLS, debug mode, string-built SQL."""
    base = _resolve(path)
    findings = []
    for f in _iter_files(base, {".py"}):
        text = f.read_text(encoding="utf-8", errors="ignore")
        for n, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            for severity, label, pat in CODE_RULES:
                if re.search(pat, line):
                    findings.append(
                        {
                            "severity": severity,
                            "issue": label,
                            "file": str(f.relative_to(ROOT)),
                            "line": n,
                            "code": line.strip()[:100],
                        }
                    )
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda x: order[x["severity"]])
    return json.dumps({"findings": findings[:60], "count": len(findings)})


def check_dependencies() -> str:
    """List unpinned packages in requirements.txt. Does not look up CVEs."""
    req = ROOT / "requirements.txt"
    if not req.exists():
        return json.dumps({"error": "requirements.txt not found"})
    unpinned, pinned = [], []
    for line in req.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        (pinned if "==" in line else unpinned).append(line)
    return json.dumps(
        {
            "pinned": pinned,
            "unpinned": unpinned,
            "note": "Version pinning only. No known-vulnerability lookup was done.",
        }
    )


def _func_src(src: str, name: str) -> str:
    m = re.search(rf"def {name}\b.*?(?=\ndef |\Z)", src, re.S)
    return m.group(0) if m else ""


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""


def audit_agent_tools() -> str:
    """Map which agents hold which tools, and flag risky combinations:
    secrets reachable by run_python, internal URLs reachable by fetch_page,
    and web content flowing into agents that can write or run code."""
    agents: dict[str, list[str]] = {}
    for f in sorted((ROOT / "agents").glob("*.py")):
        m = re.search(r"tools\s*=\s*\[([^\]]*)\]", _read(f))
        if m:
            agents[f.stem] = [t.strip() for t in m.group(1).split(",") if t.strip()]

    tools_src = _read(ROOT / "core" / "tools.py")
    findings = []
    all_tools = {t for ts in agents.values() for t in ts}

    if "run_python" in all_tools:
        if "env=" not in _func_src(tools_src, "run_python"):
            findings.append(
                {
                    "severity": "high",
                    "issue": "run_python gives AI-written code your full environment, "
                    "including API keys",
                    "fix": "pass env=_clean_env() to subprocess.run",
                }
            )
        findings.append(
            {
                "severity": "medium",
                "issue": "run_python is not a sandbox: code can read any file your "
                "user can, including .env",
                "fix": "run code in a Docker container with no secrets mounted",
            }
        )
    if "fetch_page" in all_tools:
        src = _func_src(tools_src, "fetch_page")
        if "_is_public_url" not in src and "is_private" not in src:
            findings.append(
                {
                    "severity": "medium",
                    "issue": "fetch_page can reach localhost and internal addresses "
                    "(SSRF)",
                    "fix": "block private, loopback and link-local addresses",
                }
            )
    reads_web = {a for a, ts in agents.items() if INGEST_TOOLS & set(ts)}
    acts = {a for a, ts in agents.items() if SIDE_EFFECT_TOOLS & set(ts)}
    planner = _read(ROOT / "core" / "planner.py")
    if reads_web and acts and "earlier steps" in planner:
        findings.append(
            {
                "severity": "medium",
                "issue": f"web content can reach {sorted(acts)} through the planner "
                f"(source: {sorted(reads_web)}); a malicious page could steer code "
                "execution",
                "fix": "keep human approval before run_python on plan-derived "
                "instructions, and tell action agents to treat earlier output as data",
            }
        )
    return json.dumps(
        {
            "agents": {
                a: {
                    "tools": ts,
                    "reads_untrusted_web": bool(INGEST_TOOLS & set(ts)),
                    "has_side_effects": bool(SIDE_EFFECT_TOOLS & set(ts)),
                }
                for a, ts in agents.items()
            },
            "findings": findings,
            "note": "Heuristic text checks, not a full audit.",
        }
    )


def scan_ast_risks(path: str = ".") -> str:
    """Parse Python files with ast to detect eval, exec, __import__, os.system,
    pickle.load(s), and subprocess(..., shell=True)."""
    import ast

    base = _resolve(path)
    findings = []
    for f in _iter_files(base, {".py"}):
        src = f.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        rel = str(f.relative_to(ROOT))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = ""
            if isinstance(fn, ast.Name):
                name = fn.id
            elif isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
                name = f"{fn.value.id}.{fn.attr}"
            if name in ("eval", "exec", "__import__", "os.system", "pickle.load", "pickle.loads"):
                findings.append({"file": rel, "line": node.lineno, "call": name, "severity": "high"})
            elif name.startswith("subprocess.") and any(
                kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                for kw in node.keywords
            ):
                findings.append({"file": rel, "line": node.lineno, "call": f"{name}(shell=True)", "severity": "high"})
    return json.dumps({"findings": findings[:50], "count": len(findings)})


def check_osv_vulnerabilities(req_path: str = "requirements.txt") -> str:
    """Query OSV.dev for known CVEs on pinned PyPI packages in requirements.txt."""
    import httpx

    req = _resolve(req_path)
    if not req.is_file():
        return json.dumps({"error": f"{req_path} not found", "vulnerable": []})
    queries = []
    pkgs = []
    for line in req.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "==" not in s:
            continue
        name, ver = s.split("==", 1)
        name = name.split("[")[0].strip()
        ver = ver.strip()
        pkgs.append((name, ver))
        queries.append({"package": {"name": name, "ecosystem": "PyPI"}, "version": ver})
    if not queries:
        return json.dumps({"checked": 0, "vulnerable": []})
    try:
        r = httpx.post("https://api.osv.dev/v1/querybatch", json={"queries": queries}, timeout=10)
        r.raise_for_status()
        results = r.json().get("results", [])
        vuln = []
        for (name, ver), res in zip(pkgs, results):
            vulns = res.get("vulns") or []
            if vulns:
                vuln.append({"package": name, "version": ver, "ids": [v.get("id") for v in vulns[:5]]})
        return json.dumps({"checked": len(pkgs), "vulnerable": vuln})
    except Exception as e:
        return json.dumps({"checked": len(pkgs), "error": str(e), "vulnerable": []})