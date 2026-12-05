"""Deterministic checks for the security tools, run on a seeded temp project."""

import json
import tempfile
from pathlib import Path

from core import sec_tools

FAKE_KEY = "AIza" + "B" * 35


def _build(root: Path) -> None:
    (root / "agents").mkdir()
    (root / "core").mkdir()
    (root / "workspace").mkdir()
    (root / ".gitignore").write_text(".env\nworkspace/\n")
    (root / ".env").write_text(f"GEMINI_API_KEY={FAKE_KEY}\n")
    (root / "leaked.py").write_text(f'key = "{FAKE_KEY}"\n')
    (root / "workspace" / "ignored.py").write_text(f'key = "{FAKE_KEY}"\n')
    (root / "bad.py").write_text(
        "import pickle, subprocess\n"
        "pickle.loads(x)\n"
        "subprocess.run(c, shell=True)\n"
        "# eval(commented)\n"
    )
    (root / "requirements.txt").write_text("fastapi==0.1\nhttpx\n")
    (root / "agents" / "code.py").write_text("_a = A(tools=[run_python])\n")
    (root / "core" / "tools.py").write_text(
        "def run_python(p):\n    return subprocess.run([p])\n"
    )


def main() -> None:
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        _build(root)
        sec_tools.ROOT = root

        secrets = json.loads(sec_tools.scan_secrets())
        files = {f["file"] for f in secrets["findings"]}
        results.append(("finds key in leaked.py", "leaked.py" in files))
        results.append(("skips workspace folder", not any("workspace" in x for x in files)))
        results.append(("does not flag .env as a leak", ".env" not in files))
        results.append(("never prints full key", FAKE_KEY not in json.dumps(secrets)))
        results.append(("env is gitignored", secrets["env_file"]["gitignored"] is True))

        code = json.loads(sec_tools.scan_code())
        issues = {f["issue"] for f in code["findings"]}
        results.append(("flags pickle", "unsafe pickle load" in issues))
        results.append(("flags shell=True", "subprocess with shell=True" in issues))
        results.append(("ignores commented eval", "eval/exec call" not in issues))

        deps = json.loads(sec_tools.check_dependencies())
        results.append(("finds unpinned httpx", deps["unpinned"] == ["httpx"]))

        audit = json.loads(sec_tools.audit_agent_tools())
        sev = {f["severity"] for f in audit["findings"]}
        results.append(("flags run_python env leak", "high" in sev))

        try:
            sec_tools._resolve("../outside")
            results.append(("blocks path escape", False))
        except ValueError:
            results.append(("blocks path escape", True))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")


if __name__ == "__main__":
    main()