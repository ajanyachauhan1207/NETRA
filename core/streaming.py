"""Streaming Engine: normalized incremental SSE delivery for NETRA 2.0 orchestration."""

import asyncio
import json
import time
from typing import Any, AsyncIterator

from core.execution_engine import ExecutionEngine
from core.model_gateway import GatewayRequest, get_model_gateway
from core.observability import get_observability
from nmo import get_nmo_engine


def sse_frame(event: str, data: dict[str, Any]) -> str:
    """Format a Server-Sent Events frame."""
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


async def stream_orchestration(
    task: str,
    *,
    has_attachments: bool = False,
    idempotency_key: str | None = None,
) -> AsyncIterator[str]:
    """Stream incremental lifecycle & content SSE events for a NETRA 2.0 request."""
    t0 = time.perf_counter()
    nmo = get_nmo_engine()
    plan = nmo.build_plan(task, has_attachments=has_attachments)

    yield sse_frame("request_accepted", {"task_id": plan.task_id, "strategy": plan.strategy})
    yield sse_frame(
        "classification_completed",
        {
            "task_id": plan.task_id,
            "classification": plan.classification.model_dump(),
            "selected_model": plan.selected_model_id,
            "fallback_model": plan.fallback_model_id,
            "node_count": len(plan.nodes),
        },
    )

    if plan.strategy == "DIRECT" and len(plan.nodes) == 1:
        node = plan.nodes[0]
        yield sse_frame("agent_started", {"node_id": node.node_id, "agent_id": node.agent_id})
        gw = get_model_gateway()
        req = GatewayRequest(prompt=task, role="primary", model_id=node.model_id or None, max_tokens=min(2048, node.token_budget))
        chunks: list[str] = []
        first_chunk_ms: float | None = None
        try:
            async for delta in gw.astream(req):
                if first_chunk_ms is None:
                    first_chunk_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                chunks.append(delta)
                yield sse_frame("content_delta", {"delta": delta})
            total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            get_observability().record_request_summary(total_ms=total_ms, ttft_ms=first_chunk_ms, ttf_useful_ms=first_chunk_ms, failed=False)
            yield sse_frame("agent_completed", {"node_id": node.node_id, "agent_id": node.agent_id, "state": "COMPLETED"})
            yield sse_frame("final_completed", {"task_id": plan.task_id, "status": "COMPLETED", "final_output": "".join(chunks), "total_latency_ms": total_ms})
            return
        except Exception as exc:
            total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            get_observability().record_request_summary(total_ms=total_ms, failed=True)
            yield sse_frame("execution_failed", {"task_id": plan.task_id, "error": str(exc)})
            return

    queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()
    engine = ExecutionEngine()

    async def _on_event(kind: str, payload: dict[str, Any]) -> None:
        await queue.put((kind, payload))

    async def _run() -> dict[str, Any]:
        try:
            return await engine.execute_plan(plan, on_event=_on_event, idempotency_key=idempotency_key)
        finally:
            await queue.put(None)

    runner = asyncio.create_task(_run())
    while True:
        item = await queue.get()
        if item is None:
            break
        yield sse_frame(item[0], item[1])

    res = await runner
    if res["status"] in ("COMPLETED", "PARTIAL"):
        yield sse_frame("content_delta", {"delta": res["final_output"]})
        yield sse_frame("final_completed", res)
    else:
        yield sse_frame("execution_failed", res)
