"""Adaptive Async Execution Engine supporting DIRECT, PARALLEL, SEQUENTIAL, and HYBRID DAGs."""

import asyncio
import hashlib
import time
from typing import Any, Awaitable, Callable

from cie import AgentHandoff, build_agent_context, build_handoff, get_memory_store
from core.artifacts import ArtifactManager, get_artifact_manager
from core.model_gateway import GatewayRequest, ModelGateway, get_model_gateway
from core.observability import get_observability
from core.project_memory import ProjectMemoryStore, get_project_memory
from nmo.schemas import ExecutionPlan, NodeResult, PlanNode

NodeExecutor = Callable[[PlanNode, str], Awaitable[str]]


def compute_critical_path(nodes: list[PlanNode]) -> tuple[list[str], float]:
    """Compute longest dependency-weighted path (node_ids, total_timeout_s) in the DAG."""
    node_map = {n.node_id: n for n in nodes}
    memo: dict[str, tuple[float, list[str]]] = {}

    def _longest(nid: str) -> tuple[float, list[str]]:
        if nid in memo:
            return memo[nid]
        n = node_map[nid]
        best_w = 0.0
        best_path: list[str] = []
        for dep in n.depends_on:
            if dep in node_map:
                w, p = _longest(dep)
                if w > best_w:
                    best_w = w
                    best_path = p
        memo[nid] = (best_w + n.timeout_s, [*best_path, nid])
        return memo[nid]

    best: tuple[float, list[str]] = (0.0, [])
    for n in nodes:
        cand = _longest(n.node_id)
        if cand[0] > best[0]:
            best = cand
    return best[1], round(best[0], 2)


class ExecutionEngine:
    """Async DAG executor with bounded concurrency, deadlines, idempotency, and partial recovery."""

    def __init__(
        self,
        gateway: ModelGateway | None = None,
        artifacts: ArtifactManager | None = None,
    ) -> None:
        self._gateway = gateway or get_model_gateway()
        self._artifacts = artifacts or get_artifact_manager()
        self._idempotency_cache: dict[str, dict[str, Any]] = {}

    async def _default_execute_node(self, node: PlanNode, compiled_prompt: str) -> str:
        """Default async node execution via ModelGateway (no unnecessary blocking)."""
        req = GatewayRequest(
            prompt=compiled_prompt,
            system_prompt=f"You are NETRA {node.agent_id} specialist. Be accurate and concise.",
            role="specialist" if "claude" in node.model_id or "3.8" in node.model_id else "primary",
            model_id=node.model_id or None,
            max_tokens=min(2048, node.token_budget),
            timeout_s=node.timeout_s,
        )
        resp = await self._gateway.agenerate(req)
        return resp.text

    async def execute_plan(
        self,
        plan: ExecutionPlan,
        *,
        executor: NodeExecutor | None = None,
        on_event: Callable[[str, dict[str, Any]], Awaitable[None] | None] | None = None,
        cancel_event: asyncio.Event | None = None,
        idempotency_key: str | None = None,
        resume_checkpoints: bool = True,
    ) -> dict[str, Any]:
        """Execute an NMO ExecutionPlan asynchronously with partial-result preservation."""
        if idempotency_key and idempotency_key in self._idempotency_cache:
            cached = dict(self._idempotency_cache[idempotency_key])
            cached["cache_hit"] = True
            get_observability().record_request_summary(total_ms=0.1, cache_hit=True)
            return cached

        t_start = time.perf_counter()
        deadline = time.monotonic() + plan.budgets.overall_deadline_s
        sem = asyncio.Semaphore(max(1, plan.budgets.max_concurrent_agents))
        node_map = {n.node_id: n for n in plan.nodes}
        results: dict[str, NodeResult] = {}
        handoffs: list[AgentHandoff] = []
        mem_store = get_memory_store()
        proj_mem: ProjectMemoryStore = get_project_memory()
        obs = get_observability()
        run_fn = executor or self._default_execute_node
        prior_ckpts = proj_mem.load_checkpoints(plan.task_id) if resume_checkpoints else {}
        crit_path, crit_s = compute_critical_path(plan.nodes)

        async def _emit(kind: str, payload: dict[str, Any]) -> None:
            if on_event is None:
                return
            r = on_event(kind, payload)
            if asyncio.iscoroutine(r):
                await r

        async def _run_node(node: PlanNode) -> NodeResult:
            ckpt = prior_ckpts.get(node.node_id)
            if ckpt and ckpt.get("state") == "COMPLETED":
                return NodeResult(
                    node_id=node.node_id,
                    agent_id=node.agent_id,
                    state="COMPLETED",
                    output=str(ckpt.get("output") or ""),
                    artifact_ids=list(ckpt.get("artifact_ids") or []),
                    model_id=node.model_id,
                )
            if cancel_event is not None and cancel_event.is_set():
                return NodeResult(node_id=node.node_id, agent_id=node.agent_id, state="CANCELLED")
            rem = deadline - time.monotonic()
            if rem <= 0:
                return NodeResult(node_id=node.node_id, agent_id=node.agent_id, state="TIMED_OUT", error="Deadline exceeded")

            async with sem:
                await _emit("agent_started", {"node_id": node.node_id, "agent_id": node.agent_id})
                t0 = time.perf_counter()
                dep_handoffs = [
                    h.model_copy(update={"dest_agent": node.agent_id})
                    for h in handoffs
                    if h.source_agent in {node_map[d].agent_id for d in node.depends_on if d in node_map}
                ]
                pkg = build_agent_context(
                    agent_id=node.agent_id,
                    task=node.instruction,
                    task_id=plan.task_id,
                    handoffs=dep_handoffs,
                    store=mem_store,
                )
                try:
                    out = await asyncio.wait_for(
                        run_fn(node, pkg.rendered_context),
                        timeout=min(node.timeout_s, max(0.5, deadline - time.monotonic())),
                    )
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    art_ids: list[str] = []
                    if len(out) > 1200:
                        art = self._artifacts.register_text(
                            task_id=plan.task_id,
                            name=f"{node.node_id}_{node.agent_id}.md",
                            content=out,
                            producer_agent=node.agent_id,
                        )
                        art_ids.append(art.artifact_id)
                    nr = NodeResult(
                        node_id=node.node_id,
                        agent_id=node.agent_id,
                        state="COMPLETED",
                        output=out,
                        artifact_ids=art_ids,
                        tokens=pkg.compressed_tokens,
                        latency_ms=ms,
                        model_id=node.model_id,
                    )
                    obs.record_agent_run(agent_id=node.agent_id, latency_ms=ms, tokens=pkg.compressed_tokens, failed=False)
                    await _emit("agent_completed", {"node_id": node.node_id, "agent_id": node.agent_id, "state": "COMPLETED", "latency_ms": ms})
                    return nr
                except asyncio.TimeoutError:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    obs.record_agent_run(agent_id=node.agent_id, latency_ms=ms, tokens=0, failed=True)
                    await _emit("agent_completed", {"node_id": node.node_id, "agent_id": node.agent_id, "state": "TIMED_OUT"})
                    return NodeResult(node_id=node.node_id, agent_id=node.agent_id, state="TIMED_OUT", latency_ms=ms, error="Node timed out")
                except asyncio.CancelledError:
                    return NodeResult(node_id=node.node_id, agent_id=node.agent_id, state="CANCELLED", error="Cancelled")
                except Exception as exc:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    obs.record_agent_run(agent_id=node.agent_id, latency_ms=ms, tokens=0, failed=True)
                    await _emit("agent_completed", {"node_id": node.node_id, "agent_id": node.agent_id, "state": "FAILED", "error": str(exc)})
                    return NodeResult(node_id=node.node_id, agent_id=node.agent_id, state="FAILED", latency_ms=ms, error=str(exc))

        for stage in plan.stages:
            stage_nodes = [node_map[nid] for nid in stage if nid in node_map]
            stage_results = await asyncio.gather(*[_run_node(n) for n in stage_nodes])
            for nr in stage_results:
                results[nr.node_id] = nr
                proj_mem.save_checkpoint(
                    execution_id=plan.task_id,
                    node_id=nr.node_id,
                    agent_id=nr.agent_id,
                    state=nr.state,
                    output=nr.output,
                    artifact_ids=nr.artifact_ids,
                )
                if nr.state == "COMPLETED":
                    h = build_handoff(
                        source_agent=nr.agent_id,
                        dest_agent="*",
                        task_id=plan.task_id,
                        status="ok",
                        answer=nr.output,
                        artifacts=nr.artifact_ids,
                    )
                    handoffs.append(h)
                    mem_store.add_handoff(h)

        completed = [r for r in results.values() if r.state == "COMPLETED"]
        if len(completed) == 1 and not plan.requires_synthesis:
            final_output = completed[0].output
        elif completed:
            await _emit("synthesis_started", {"nodes": len(completed)})
            final_output = "\n\n".join(f"[{r.agent_id}] {r.output}" for r in completed)
        else:
            final_output = "Execution failed: no specialist nodes completed."

        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        all_ok = len(completed) == len(plan.nodes)
        obs.record_request_summary(total_ms=total_ms, failed=(len(completed) == 0), cache_hit=False)

        out_payload = {
            "task_id": plan.task_id,
            "strategy": plan.strategy,
            "status": "COMPLETED" if all_ok else ("PARTIAL" if completed else "FAILED"),
            "final_output": final_output,
            "node_results": [r.model_dump() for r in results.values()],
            "artifacts": [a.model_dump() for a in self._artifacts.list_for_task(plan.task_id)],
            "total_latency_ms": total_ms,
            "critical_path": crit_path,
            "critical_path_budget_s": crit_s,
            "cache_hit": False,
        }
        if idempotency_key and all_ok:
            sig = hashlib.sha256(f"{plan.task}:{idempotency_key}".encode()).hexdigest()[:16]
            self._idempotency_cache[idempotency_key] = {**out_payload, "idempotency_sig": sig}
        return out_payload
