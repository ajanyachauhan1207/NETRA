"""Deterministic tests for the NETRA knowledge graph and /graph endpoint."""

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from api.main import graph
from core import knowledge_graph, planner
from core.agent import AgentResult, Step


def main() -> None:
    results: list[tuple[str, bool]] = []
    orig_path = knowledge_graph.GRAPH_PATH

    with tempfile.TemporaryDirectory() as tmp:
        knowledge_graph.GRAPH_PATH = Path(tmp) / "graph.json"
        try:
            knowledge_graph.add_edge("goal:churn", "used_agent", "agent:ml")
            knowledge_graph.add_edge("goal:churn", "used_agent", "agent:ml")
            knowledge_graph.add_edge("agent:ml", "produced", "artifact:best_model.joblib")

            s = knowledge_graph.summary()
            results.append(("deduplicates identical edges", s["edges"] == 2))
            results.append(("counts distinct nodes", s["nodes"] == 3))
            results.append(("neighbors finds connected edges", len(knowledge_graph.neighbors("agent:ml")) == 2))

            g_api = graph()
            results.append(("GET /graph returns summary", g_api["edges"] == 2))

            fake_steps = [
                Step("tool_result", "clean_dataset", '{"output_file": "clean.csv"}'),
                Step("final", "data", "Done."),
            ]
            fake_res = AgentResult(answer="Done.", steps=fake_steps, seconds=0.1, tokens=10)
            fake_mod = SimpleNamespace(
                run=lambda state: {"agent": "data", "result": "Done."},
                _agent=SimpleNamespace(last_result=fake_res),
            )
            with patch.dict(planner.AGENTS, {"data": fake_mod}), patch.object(
                planner, "make_plan", return_value=[{"agent": "data", "instruction": "clean"}]
            ), patch.object(planner.memory, "add"):
                planner.run_plan("clean data")

            s2 = knowledge_graph.summary()
            results.append(("planner records goal->agent and agent->artifact", s2["edges"] == 4))
        finally:
            knowledge_graph.GRAPH_PATH = orig_path

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")


if __name__ == "__main__":
    main()
