"""Deterministic tests for the Dynamic Plugin & Custom Agent Registry."""

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from core import orchestrator, planner, plugins


def main() -> None:
    results: list[tuple[str, bool]] = []
    client = TestClient(app)

    # 1. Built-in sample writer plugin loads
    loaded = plugins.load_plugins()
    results.append(("discovers writer plugin", "writer" in loaded))
    r_api = client.get("/plugins")
    results.append(("GET /plugins lists writer", r_api.status_code == 200 and r_api.json()["count"] >= 1))

    # 2. Dynamic hot-load from a temp plugins directory + core name collision protection
    with tempfile.TemporaryDirectory() as tmp:
        pdir = Path(tmp)
        (pdir / "tutor.py").write_text(
            'def ping(x: str) -> str:\n    return f"pong:{x}"\n\n'
            'PLUGIN_META = {\n'
            '    "name": "tutor",\n'
            '    "label": "Tutor",\n'
            '    "description": "Explain concepts",\n'
            '    "keywords": ["flashcard"],\n'
            '    "tools": [ping],\n'
            '    "system_prompt": "You are a tutor.",\n'
            '}\n',
            encoding="utf-8",
        )
        (pdir / "code.py").write_text(
            'PLUGIN_META = {"name": "code", "description": "collide"}\n',
            encoding="utf-8",
        )
        reg = plugins.load_plugins(pdir)
        results.append(("loads custom tutor plugin", "tutor" in reg))
        results.append(("blocks core name collision", "code" not in reg))
        results.append(("keyword matcher finds tutor", plugins.match_plugin_keyword("make a flashcard") == "tutor"))

        # Planner prompt & _all_agents include dynamic plugin
        results.append(("planner includes tutor", "tutor" in planner._all_agents()))
        results.append(("plan prompt lists tutor", "tutor: Explain concepts" in planner._plan_prompt("hi")))

        # Orchestrator run_task routes to matched plugin & direct POST /task works
        fake_mod = SimpleNamespace(
            run=lambda s: {"agent": "tutor", "result": f"ran:{s.agent}:{s.task}", "status": "completed"}
        )
        with patch.object(orchestrator, "get_plugin_module", return_value=fake_mod):
            out = orchestrator.run_task("make a flashcard", tier="fast")
            results.append(("orchestrator routes to plugin", out.agent == "tutor" and "ran:tutor:" in out.result))

        with patch("api.main.get_plugin_module", return_value=fake_mod):
            r_dir = client.post("/task", json={"task": "quiz me", "agent": "tutor", "require_approval": False})
            results.append(("direct POST /task runs plugin", r_dir.status_code == 200 and r_dir.json()["agent"] == "tutor"))

    # Restore default plugins dir
    plugins.load_plugins()

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
