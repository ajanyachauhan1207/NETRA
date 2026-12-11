"""Offline deterministic unit, concurrency, failure-injection, and API tests for NETRA 2.0."""

import asyncio
import time
from fastapi.testclient import TestClient

from agents import eval_agent
from api.main import app
from core.artifacts import ArtifactManager
from core.execution_engine import ExecutionEngine
from core.model_registry import get_model_registry
from core.observability import get_observability
from core.reliability import CircuitBreaker, is_permanent_error, retry_async
from nic.classifier import classify_request
from nmo import get_nmo_engine


async def _run_async_tests() -> list[tuple[str, bool]]:
    res: list[tuple[str, bool]] = []

    # 1. Model Registry & NIC Hybrid Classifier
    reg = get_model_registry()
    prim = reg.select(role="primary", provider="openrouter")
    fall = reg.select(role="fallback", provider="openrouter")
    res.append(("ModelRegistry has primary & fallback openrouter specs", prim is not None and fall is not None))

    c_dir = classify_request("what is python")
    c_par = classify_request("search python asyncio and scan security secrets")
    res.append(("NIC classifies simple query as DIRECT", c_dir.execution_strategy == "DIRECT"))
    res.append(("NIC classifies multi-part query as PARALLEL/HYBRID/SEQUENTIAL", c_par.execution_strategy in ("PARALLEL", "HYBRID", "SEQUENTIAL")))

    # 2. CircuitBreaker & Reliability
    cb = CircuitBreaker("test_prov", failure_threshold=2, recovery_timeout_s=1.0)
    cb.record_failure()
    cb.record_failure()
    res.append(("CircuitBreaker opens after threshold failures", cb.state == "OPEN" and not cb.allow_request()))
    res.append(("is_permanent_error detects 401", is_permanent_error(RuntimeError("HTTP 401 unauthorized"))))

    attempts = 0

    async def _fail_perm():
        nonlocal attempts
        attempts += 1
        raise RuntimeError("401 invalid_api_key")

    try:
        await retry_async(_fail_perm, max_attempts=3)
    except RuntimeError:
        pass
    res.append(("retry_async does not retry permanent 401 errors", attempts == 1))

    # 3. Parallel ExecutionEngine concurrency & partial recovery
    nmo = get_nmo_engine()
    plan = nmo.build_plan("scan security secrets and inspect data.csv")
    if len(plan.nodes) < 2:
        plan.nodes.append(plan.nodes[0].model_copy(update={"node_id": "n2", "agent_id": "data", "depends_on": []}))
        plan.stages = [[n.node_id for n in plan.nodes]]
        plan.strategy = "PARALLEL"

    engine = ExecutionEngine()

    async def _mock_parallel(node, prompt: str) -> str:
        await asyncio.sleep(0.08)
        return f"done:{node.agent_id}"

    t0 = time.perf_counter()
    out_par = await engine.execute_plan(plan, executor=_mock_parallel, idempotency_key="idem_1")
    elapsed = time.perf_counter() - t0
    res.append(("PARALLEL execution runs concurrently", out_par["status"] == "COMPLETED" and elapsed < 0.25))

    # Idempotency cache hit
    out_cached = await engine.execute_plan(plan, executor=_mock_parallel, idempotency_key="idem_1")
    res.append(("Idempotency cache returns cached result", out_cached.get("cache_hit") is True))

    # Failure injection: 1 node fails, other succeeds -> PARTIAL recovery
    async def _mock_partial(node, prompt: str) -> str:
        if node.node_id == plan.nodes[0].node_id:
            raise RuntimeError("simulated node crash")
        return "survived_ok"

    out_part = await engine.execute_plan(plan.model_copy(update={"task_id": "t_part"}), executor=_mock_partial, resume_checkpoints=False)
    res.append(("Partial-result recovery preserves surviving node output", out_part["status"] == "PARTIAL" and "survived_ok" in out_part["final_output"]))

    # Timeout injection
    plan_to = plan.model_copy(deep=True)
    plan_to.task_id = "t_timeout"
    plan_to.nodes[0].timeout_s = 0.05

    async def _mock_slow(node, prompt: str) -> str:
        await asyncio.sleep(0.3)
        return "late"

    out_to = await engine.execute_plan(plan_to, executor=_mock_slow, resume_checkpoints=False)
    states = {nr["node_id"]: nr["state"] for nr in out_to["node_results"]}
    res.append(("Timeout sets TIMED_OUT node state", states[plan_to.nodes[0].node_id] == "TIMED_OUT"))

    # Cancellation propagation
    ev = asyncio.Event()
    ev.set()
    out_cancel = await engine.execute_plan(plan.model_copy(update={"task_id": "t_cancel"}), executor=_mock_parallel, cancel_event=ev, resume_checkpoints=False)
    res.append(("Cancel event marks nodes CANCELLED", all(nr["state"] == "CANCELLED" for nr in out_cancel["node_results"])))

    return res


def main() -> int:
    results = asyncio.run(_run_async_tests())

    # 4. Versioned ArtifactManager
    am = ArtifactManager()
    a1 = am.register_text(task_id="t_art", name="report.md", content="v1 content", producer_agent="research")
    a2 = am.register_text(task_id="t_art", name="report.md", content="v2 content", producer_agent="research")
    results.append(("ArtifactManager increments versions", a1.version == 1 and a2.version == 2))

    # 5. 8th Specialist EvaluationAgent
    chk = eval_agent.check_grounding("Accuracy is 0.91", "Measured accuracy: 0.91")
    results.append(("EvaluationAgent check_grounding passes grounded output", '"grounded": true' in chk))

    # 6. FastAPI /v2/models & /v2/observability
    client = TestClient(app)
    r_m = client.get("/v2/models")
    r_o = client.get("/v2/observability")
    results.append(("GET /v2/models returns 200", r_m.status_code == 200 and "models" in r_m.json()))
    results.append(("GET /v2/observability returns 200 with p50/p95/p99", r_o.status_code == 200 and "p95" in r_o.json().get("latency_ms", {})))

    obs_snap = get_observability().snapshot()
    results.append(("Observability tracks requests", obs_snap["totals"]["requests"] >= 1))

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} | {name}")
        failed += not ok
    print(f"\n{len(results) - failed}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
