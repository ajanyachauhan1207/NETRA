"""Offline deterministic tests for NETRA 2.0 Advanced Autonomous Execution (Modules 1-9)."""

import asyncio
from fastapi.testclient import TestClient

from agents.eval_agent import verify_analytical, verify_research, verify_software
from api.main import app
from core.execution_engine import ExecutionEngine, compute_critical_path
from core.jobs import clear_jobs, pause_job, resume_job, submit_job
from core.project_memory import ProjectMemoryStore
from core.resource_manager import AdaptiveResourceManager
from core.tool_registry import get_tool_registry
from nmo.autonomous_loop import AutonomousExecutor
from nmo.hierarchical_planner import DecompositionRequest, HierarchicalTaskPlanner


async def _async_tests() -> list[tuple[str, bool]]:
    res: list[tuple[str, bool]] = []

    # Module 1: Hierarchical Task Planner & NMO-gated decomposition
    hp = HierarchicalTaskPlanner(max_depth=2, max_nodes=6)
    hier = hp.plan_hierarchy("clean data.csv and train ml model")
    parent_id = hier.sub_objectives[0].tasks[0].task_id
    dec_ok = hp.approve_decomposition(
        hier,
        DecompositionRequest(
            parent_task_id=parent_id,
            requesting_agent="data",
            reason="split cleaning",
            proposed_tasks=[{"agent_id": "data", "instruction": "impute missing values in data.csv"}],
        ),
    )
    dec_dup = hp.approve_decomposition(
        hier,
        DecompositionRequest(
            parent_task_id=parent_id,
            requesting_agent="data",
            reason="dup",
            proposed_tasks=[{"agent_id": "data", "instruction": "impute missing values in data.csv"}],
        ),
    )
    res.append(("Hierarchical planner approves valid decomposition & blocks duplicate fragmentation", dec_ok.approved and not dec_dup.approved))

    # Module 2 & 4: Critical path + Checkpointed DAG crash recovery
    plan = hp.to_execution_plan(hier)
    cpath, cbudget = compute_critical_path(plan.nodes)
    res.append(("DAG compute_critical_path returns valid path", len(cpath) >= 1 and cbudget > 0))

    pm = ProjectMemoryStore()
    pm.save_checkpoint(
        execution_id=plan.task_id,
        node_id=plan.nodes[0].node_id,
        agent_id=plan.nodes[0].agent_id,
        state="COMPLETED",
        output="restored_from_checkpoint",
        artifact_ids=[],
    )
    executed_nodes: list[str] = []

    async def _track_exec(node, prompt: str) -> str:
        executed_nodes.append(node.node_id)
        return f"fresh:{node.node_id}"

    out_resume = await ExecutionEngine().execute_plan(plan, executor=_track_exec)
    res.append(("Checkpointed resume skips COMPLETED node", plan.nodes[0].node_id not in executed_nodes and "restored_from_checkpoint" in out_resume["final_output"]))

    # Module 3: Bounded Autonomous Execution Loop (Error -> Correction -> Verified Complete)
    call_num = 0

    async def _loop_exec(node, prompt: str) -> str:
        nonlocal call_num
        call_num += 1
        if call_num == 1:
            return ""  # triggers empty_software_output -> correction iteration 2
        return "Implemented module and tests passed (exit=0)."

    loop_out = await AutonomousExecutor(max_iterations=3).run("write python helper", domain="software", executor=_loop_exec)
    res.append(("Autonomous loop diagnoses failure and succeeds on correction", loop_out["verified_complete"] and loop_out["iterations_used"] == 2))

    # Bounded max_iterations enforcement
    async def _always_bad(node, prompt: str) -> str:
        return ""

    bounded = await AutonomousExecutor(max_iterations=2).run("fail forever", domain="software", executor=_always_bad)
    res.append(("Autonomous loop respects max_iterations cap", not bounded["verified_complete"] and bounded["iterations_used"] == 2))

    # Module 7: AdaptiveResourceManager
    rm = AdaptiveResourceManager(min_concurrency=1, max_concurrency=4)
    async with rm.acquire(timeout_s=1.0):
        rm.record_success(120.0, 0.001)
    rm.record_rate_limit(cooldown_s=0.05)
    res.append(("AdaptiveResourceManager tracks window & rate-limit backpressure", rm.current_window >= 1 and rm.snapshot()["rate_limits"] == 1))

    return res


def main() -> int:
    results = asyncio.run(_async_tests())

    # Module 4: Project snapshots & ADRs
    pm = ProjectMemoryStore()
    snap = pm.save_snapshot("proj_alpha", {"stage": "verified"})
    loaded = pm.latest_snapshot("proj_alpha")
    adr = pm.record_adr("proj_alpha", "Use OpenRouter Gateway", "Primary+Fallback", "Single key optimization")
    results.append(("ProjectMemoryStore persists versioned snapshots & ADRs", loaded is not None and loaded["version"] == snap["version"] and adr["title"] == "Use OpenRouter Gateway"))

    # Module 5: Domain-specific deterministic verifiers
    results.append(("verify_software detects static risk", not verify_software("eval(user_input)")["passed"]))
    results.append(("verify_research detects ungrounded URL", not verify_research("See https://fake.example.com", "Evidence has no URLs")["passed"]))
    results.append(("verify_analytical checks quantitative metrics", verify_analytical("Mean is 42.5", "Measured 42.5")["passed"]))

    # Module 6: Centralized ToolRegistry
    tr = get_tool_registry()
    blocked = tr.execute("write_file", {"path": "x.txt", "content": "hi"}, approved=False)
    bad_schema = tr.execute("read_file", {})
    results.append(("ToolRegistry blocks unapproved write_file & invalid schema", not blocked.ok and "Authorization required" in blocked.error and not bad_schema.ok))

    # Module 8: Durable Job pause/resume + API routes
    clear_jobs()
    j = submit_job("test durable job", mode="task")
    paused = pause_job(j.job_id)
    resumed = resume_job(j.job_id)
    results.append(("Durable jobs support pause and resume", paused.job_id == j.job_id and resumed.job_id == j.job_id and resumed.status in ("queued", "running", "completed", "failed")))
    clear_jobs()

    client = TestClient(app)
    r_tools = client.get("/v2/tools")
    r_res = client.get("/v2/resources")
    results.append(("GET /v2/tools & /v2/resources return 200", r_tools.status_code == 200 and r_res.status_code == 200))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
