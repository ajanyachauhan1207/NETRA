"""Module 9: Offline deterministic benchmark for NETRA 2.0 Autonomous Execution."""

import asyncio
import time
from core.execution_engine import ExecutionEngine
from core.observability import _percentile
from core.project_memory import ProjectMemoryStore
from nmo.autonomous_loop import AutonomousExecutor
from nmo.hierarchical_planner import HierarchicalTaskPlanner


async def _run_suite() -> list[dict]:
    hp = HierarchicalTaskPlanner()
    engine = ExecutionEngine()
    pm = ProjectMemoryStore()
    rows: list[dict] = []

    async def _sim_exec(node, prompt: str) -> str:
        await asyncio.sleep(0.04)
        return f"{node.agent_id} verified output 95.0 (exit=0)"

    # 1. Simple, Research, Coding, Data, Multi-agent benchmarks
    for name, goal, domain in [
        ("simple_task", "what is python", "research"),
        ("multi_stage_research", "search fastapi docs and summarize", "research"),
        ("complex_coding", "write python rate limiter with unit tests", "software"),
        ("data_analysis", "inspect sales.csv and compute correlation", "analytical"),
        ("multi_agent_workflow", "clean data.csv and train ml model and prepare dockerfile", "software"),
    ]:
        lats: list[float] = []
        ok_cnt = 0
        calls = 0
        for _ in range(3):
            t0 = time.perf_counter()
            out = await AutonomousExecutor(max_iterations=2).run(goal, domain=domain, executor=_sim_exec)
            lats.append(round((time.perf_counter() - t0) * 1000.0, 2))
            if out["verified_complete"]:
                ok_cnt += 1
            calls += out["model_calls"]
        s = sorted(lats)
        rows.append(
            {
                "benchmark": name,
                "p50_ms": _percentile(s, 50),
                "p95_ms": _percentile(s, 95),
                "p99_ms": _percentile(s, 99),
                "completion_rate": round(ok_cnt / 3, 2),
                "avg_calls": round(calls / 3, 2),
            }
        )

    # 2. Long-running checkpoint recovery benchmark
    hier = hp.plan_hierarchy("clean data.csv and train ml model")
    plan = hp.to_execution_plan(hier)
    pm.save_checkpoint(execution_id=plan.task_id, node_id=plan.nodes[0].node_id, agent_id=plan.nodes[0].agent_id, state="COMPLETED", output="ckpt_ok", artifact_ids=[])
    t0 = time.perf_counter()
    resumed = await engine.execute_plan(plan, executor=_sim_exec)
    rows.append(
        {
            "benchmark": "checkpoint_recovery_workflow",
            "p50_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "recovery_status": resumed["status"],
        }
    )
    return rows


if __name__ == "__main__":
    for r in asyncio.run(_run_suite()):
        print(r)
