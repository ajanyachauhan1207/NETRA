"""Offline deterministic benchmark comparing legacy sequential execution vs NETRA 2.0 async DAGs."""

import asyncio
import time
from core.execution_engine import ExecutionEngine
from nmo import get_nmo_engine
from nmo.schemas import PlanNode


async def _bench_case(name: str, nodes: list[PlanNode], sim_step_s: float = 0.08) -> dict:
    # Legacy sequential baseline
    t0 = time.perf_counter()
    for _ in nodes:
        await asyncio.sleep(sim_step_s)
    legacy_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # NETRA 2.0 ExecutionEngine
    nmo = get_nmo_engine()
    plan = nmo.build_plan(name)
    plan.nodes = nodes
    plan.stages = nmo.resolve_stages(nodes)
    plan.requires_synthesis = len(nodes) > 1
    engine = ExecutionEngine()

    async def _sim_exec(node: PlanNode, prompt: str) -> str:
        await asyncio.sleep(sim_step_s)
        return f"result:{node.agent_id}"

    t1 = time.perf_counter()
    out = await engine.execute_plan(plan, executor=_sim_exec)
    netra2_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    speedup = round(legacy_ms / max(0.1, netra2_ms), 2)
    return {
        "case": name,
        "nodes": len(nodes),
        "stages": len(plan.stages),
        "legacy_seq_ms": legacy_ms,
        "netra2_ms": netra2_ms,
        "speedup_x": speedup,
        "status": out["status"],
    }


async def main() -> None:
    simple = [PlanNode(node_id="n1", agent_id="research", instruction="simple qa")]
    moderate = [
        PlanNode(node_id="n1", agent_id="research", instruction="search docs"),
        PlanNode(node_id="n2", agent_id="security", instruction="scan secrets"),
        PlanNode(node_id="n3", agent_id="data", instruction="profile csv"),
    ]
    complex_hybrid = [
        PlanNode(node_id="n1", agent_id="data", instruction="clean csv"),
        PlanNode(node_id="n2", agent_id="security", instruction="audit code"),
        PlanNode(node_id="n3", agent_id="ml", instruction="train model", depends_on=["n1"]),
        PlanNode(node_id="n4", agent_id="deploy", instruction="prepare dockerfile", depends_on=["n2", "n3"]),
    ]
    for case in [
        await _bench_case("simple_direct", simple),
        await _bench_case("moderate_parallel_3", moderate),
        await _bench_case("complex_hybrid_4", complex_hybrid),
    ]:
        print(case)


if __name__ == "__main__":
    asyncio.run(main())
