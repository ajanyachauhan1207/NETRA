"""NETRA CLI: run tasks, multi-step plans, inspect status, or train the neural router."""

import json
import sys

from core.knowledge_graph import summary as graph_summary
from core.memory import stats as memory_stats
from core.neural_router import brain_status, train_from_logs
from core.orchestrator import run_task
from core.planner import run_plan


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        print(
            "usage: python -m core.cli <command> [args]\n"
            "  task <prompt>    Route and run a single task\n"
            "  plan <goal>      Plan and run a multi-step workflow\n"
            "  train-router     Train/retrain the local MLP neural router\n"
            "  status           Show neural router, memory, and graph status"
        )
        return 0

    cmd, rest = args[0], " ".join(args[1:]).strip()
    if cmd == "task" and rest:
        res = run_task(rest)
        print(f"[{res.agent}] ({res.status})\n{res.result}")
        return 0
    if cmd == "plan" and rest:
        res = run_plan(rest)
        print(f"Plan {res['plan_id']} | all_ok={res['all_ok']}\n{res['final']}")
        return 0
    if cmd == "train-router":
        print(json.dumps(train_from_logs(), indent=2))
        return 0
    if cmd == "status":
        print(
            json.dumps(
                {
                    "router": brain_status(),
                    "memory": memory_stats(),
                    "graph": graph_summary(),
                },
                indent=2,
            )
        )
        return 0

    print(f"Unknown command or missing argument: {' '.join(args)}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
