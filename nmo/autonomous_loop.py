"""Module 3: Bounded Autonomous Execution Loop (Plan -> Execute -> Test -> Evaluate -> Correct)."""

import time
from typing import Any

from agents.eval_agent import verify_task_output
from core.execution_engine import ExecutionEngine, NodeExecutor
from nmo.hierarchical_planner import HierarchicalTaskPlanner


class AutonomousExecutor:
    """Executes hierarchical objectives in a strictly bounded verification & correction loop."""

    def __init__(
        self,
        *,
        max_iterations: int = 3,
        max_model_calls: int = 12,
        max_tokens: int = 24_000,
        overall_deadline_s: float = 90.0,
    ) -> None:
        self.max_iterations = max(1, min(max_iterations, 5))
        self.max_model_calls = max(1, max_model_calls)
        self.max_tokens = max(500, max_tokens)
        self.overall_deadline_s = max(5.0, overall_deadline_s)
        self._planner = HierarchicalTaskPlanner()
        self._engine = ExecutionEngine()

    async def run(
        self,
        goal: str,
        *,
        domain: str = "software",
        evidence: str = "",
        executor: NodeExecutor | None = None,
    ) -> dict[str, Any]:
        t0 = time.monotonic()
        deadline = t0 + self.overall_deadline_s
        hierarchy = self._planner.plan_hierarchy(goal, overall_deadline_s=self.overall_deadline_s)
        plan = self._planner.to_execution_plan(hierarchy)

        total_tokens = 0
        model_calls = 0
        history: list[dict[str, Any]] = []
        last_out: dict[str, Any] = {}
        last_ver: dict[str, Any] = {"passed": False, "failures": ["not_executed"]}

        for iteration in range(1, self.max_iterations + 1):
            if time.monotonic() >= deadline:
                break
            if total_tokens >= self.max_tokens or model_calls >= self.max_model_calls:
                break

            last_out = await self._engine.execute_plan(
                plan,
                executor=executor,
                resume_checkpoints=(iteration == 1),
            )
            iter_tokens = sum(int(nr.get("tokens") or 0) for nr in last_out.get("node_results", []))
            total_tokens += iter_tokens
            model_calls += len(last_out.get("node_results", []))

            answer = str(last_out.get("final_output") or "")
            last_ver = verify_task_output(domain, answer, evidence=evidence or answer)
            history.append(
                {
                    "iteration": iteration,
                    "status": last_out.get("status"),
                    "verification": last_ver,
                    "tokens": iter_tokens,
                }
            )
            if last_ver["passed"] and last_out.get("status") == "COMPLETED":
                break

            # Targeted correction diagnosis for next iteration
            diag = "; ".join(last_ver.get("failures") or ["incomplete_execution"])
            for n in plan.nodes:
                n.instruction = f"{goal}\n\n[Autonomous Correction Iteration {iteration + 1}] Fix: {diag}"

        verified_complete = bool(last_ver.get("passed")) and last_out.get("status") == "COMPLETED"
        return {
            "objective_id": hierarchy.objective_id,
            "goal": goal,
            "verified_complete": verified_complete,
            "iterations_used": len(history),
            "total_tokens": total_tokens,
            "model_calls": model_calls,
            "verification": last_ver,
            "history": history,
            "result": last_out,
        }
