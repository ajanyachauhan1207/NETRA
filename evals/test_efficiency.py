"""Deterministic tests for resource efficiency, budgets, lazy imports, and UI."""

import sys
from types import SimpleNamespace
from unittest.mock import patch

from api.main import dashboard, metrics
from core import agent as agent_mod
from core.llm import TIERS


def _fake_call_resp(name: str):
    call = SimpleNamespace(name=name, args={})
    cand = SimpleNamespace(content=SimpleNamespace(role="model", parts=[]))
    return SimpleNamespace(
        function_calls=[call],
        candidates=[cand],
        text="",
        usage_metadata=SimpleNamespace(total_token_count=600),
    )


def main() -> None:
    results: list[tuple[str, bool]] = []

    # 1. Lazy ML imports: importing api.main / orchestrator should not load pandas/sklearn
    results.append(("pandas not eagerly imported", "pandas" not in sys.modules))
    results.append(("sklearn not eagerly imported", "sklearn" not in sys.modules))

    # 2. LLM tiers
    results.append(("fast tier prefers flash-lite", "lite" in TIERS["fast"][0]))
    results.append(("balanced tier prefers flash", "lite" not in TIERS["balanced"][0]))

    # 3. Token budget guard
    def ping() -> str:
        return "pong"

    ag = agent_mod.BaseAgent(tools=[ping])
    ag.max_tokens = 500
    with patch.object(agent_mod, "generate", return_value=_fake_call_resp("ping")), patch.object(
        agent_mod, "log_run"
    ):
        res_tok = ag.run("loop")
    results.append(("token budget stops run", res_tok.answer == "Stopped: token budget exceeded."))

    # 4. Timeout budget guard
    ag2 = agent_mod.BaseAgent(tools=[ping])
    ag2.timeout_seconds = 0.0
    with patch.object(agent_mod, "log_run"):
        res_to = ag2.run("slow")
    results.append(("timeout budget stops run", res_to.answer == "Stopped: timeout exceeded."))

    # 5. Dashboard & metrics endpoints
    resp = dashboard()
    results.append(("dashboard HTML served", "NETRA Control Center" in resp.body.decode("utf-8")))
    m = metrics()
    results.append(
        ("metrics returns expected keys", {"total_runs", "total_tokens", "avg_seconds", "by_agent"} <= set(m))
    )

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")


if __name__ == "__main__":
    main()
