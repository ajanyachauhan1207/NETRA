"""FastAPI app. POST /task runs one task through NETRA Core."""

import asyncio
import hashlib
import hmac
import json
import re
import secrets
import time
import uuid
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core.config import get_settings, require_valid_production_env

from core.jobs import cancel_job, get_job, list_jobs, submit_job
from core.knowledge_graph import summary as graph_summary
from core.memory import search as memory_search, stats_dict as memory_stats
from core.llm import ask
from core.migrations import migration_status, run_migrations
from core.neural_router import (
    brain_status,
    list_router_versions,
    predict_all,
    predict_risk,
    rollback_router,
    train_from_logs,
)
from core.router_outcomes import outcome_summary, record_feedback
from core.models import (
    ApprovalDecision,
    ApprovalRequest,
    JobRequest,
    JobStatus,
    PlanResponse,
    TaskRequest,
    TaskResponse,
    TaskState,
)
from core.orchestrator import run_task
from core.planner import AGENTS, run_plan
from core.plugins import get_plugin_module, list_plugins, load_plugins
from core.policies import decide_approval, list_approvals
from core.rbac import list_audit, record_audit, require_role
from core.scheduler import create_schedule, delete_schedule, list_schedules, trigger_schedule
from core.search_engine import run_search, stream_search
from core.telemetry import record_latency, record_request, snapshot as telemetry_snapshot
from core.templates import delete_template, list_templates, save_template
from core.tools import WORKSPACE, _safe, project_workspace
from core.trace import prune_logs

app = FastAPI(title="NETRA", version="0.1.0")


@app.on_event("startup")
def _preload_nic_background() -> None:
    """Validate production auth config and warm up local neural router off the event loop."""
    import threading

    require_valid_production_env()

    def _warm() -> None:
        try:
            from core.neural_router import _load_brain
            from nic.encoders.semantic_encoder import get_semantic_encoder
            from nic.serving.adapter import _DEFAULT_ADAPTER

            _load_brain()
            get_semantic_encoder().encode_text(["warmup"])
            _DEFAULT_ADAPTER._ensure_loaded()
        except Exception:
            pass

    threading.Thread(target=_warm, name="nic-preload", daemon=True).start()

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def trace_and_timing(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID") or uuid.uuid4().hex[:12]
    start = time.perf_counter()

    limit = get_settings().rate_limit_per_min
    remaining = None
    if limit > 0 and request.url.path not in ("/health", "/"):
        key = request.headers.get("X-API-Key") or (
            request.client.host if request.client else "anon"
        )
        now = time.time()
        bucket = [t for t in _RATE_BUCKETS[key] if now - t < 60.0]
        if len(bucket) >= limit:
            _RATE_BUCKETS[key] = bucket
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
                headers={"X-Trace-ID": trace_id, "X-RateLimit-Remaining": "0"},
            )
        bucket.append(now)
        _RATE_BUCKETS[key] = bucket
        remaining = str(limit - len(bucket))

    response = await call_next(request)
    ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Trace-ID"] = trace_id
    response.headers["X-Process-Time-Ms"] = str(ms)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'"
    )
    if remaining is not None:
        response.headers["X-RateLimit-Remaining"] = remaining
    return response


_require_viewer = require_role("viewer")
_require_runner = require_role("runner")
_require_admin = require_role("admin")


_DASHBOARD = Path(__file__).resolve().parent.parent / "apps" / "web" / "index.html"
_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "apps" / "frontend" / "dist"
_LOG_FILE = Path(__file__).resolve().parent.parent / "logs" / "runs.jsonl"

if (_FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=_FRONTEND_DIST / "assets"), name="frontend-assets")


@app.get("/", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    """Serve the NETRA Neural Iris frontend (or classic dashboard fallback)."""
    spa_index = _FRONTEND_DIST / "index.html"
    if spa_index.is_file():
        return HTMLResponse(
            spa_index.read_text(encoding="utf-8"),
            headers={"Cache-Control": "no-store"},
        )
    if _DASHBOARD.is_file():
        return HTMLResponse(_DASHBOARD.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>NETRA API</h1><p>Dashboard not found.</p>")


@app.get("/classic", response_class=HTMLResponse)
def classic_dashboard() -> HTMLResponse:
    """Serve the classic single-file NETRA Control Center dashboard."""
    if _DASHBOARD.is_file():
        return HTMLResponse(_DASHBOARD.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>NETRA API</h1><p>Classic dashboard not found.</p>")


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check for the NETRA API."""
    return {"status": "ok"}


@app.get("/graph", dependencies=[Depends(_require_viewer)])
def graph() -> dict:
    """Return knowledge graph summary and recent entity relationships."""
    return graph_summary()


@app.get("/router/status", dependencies=[Depends(_require_viewer)])
def router_status() -> dict:
    """Return status and training metrics for the local MLP neural router."""
    return brain_status()


@app.post("/router/train", dependencies=[Depends(_require_admin)])
def router_train() -> dict:
    """Train or retrain the local MLP neural router (seeds + clean run logs)."""
    return train_from_logs()


@app.get("/router/predict", dependencies=[Depends(_require_viewer)])
def router_predict(task: str = "") -> dict:
    """Inspect all Neural Intelligence Engine predictions for a prompt."""
    return predict_all(task)


@app.get("/router/versions", dependencies=[Depends(_require_viewer)])
def router_versions() -> dict:
    """List saved neural router versions and validation comparison metrics."""
    return list_router_versions()


@app.post("/router/rollback", dependencies=[Depends(_require_admin)])
def router_rollback(version: str | None = None) -> dict:
    """Roll back the active neural router to a previous validated version."""
    try:
        return rollback_router(version=version)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


class RouterFeedbackRequest(BaseModel):
    task_prefix: str
    quality_score: float
    feedback: str = ""


@app.post("/router/feedback", dependencies=[Depends(_require_viewer)])
def router_feedback(body: RouterFeedbackRequest) -> dict:
    """Attach user feedback / quality score to a recent routing outcome."""
    ok = record_feedback(body.task_prefix, body.quality_score, body.feedback)
    return {"recorded": ok}


@app.get("/router/outcomes", dependencies=[Depends(_require_viewer)])
def router_outcomes() -> dict:
    """Return aggregated routing outcomes and quality metrics."""
    return outcome_summary()


@app.get("/nic/status", dependencies=[Depends(_require_viewer)])
def nic_status() -> dict:
    """Return NIC Neural Intelligence Core subsystem status and shadow agreement summary."""
    from nic.serving.adapter import _DEFAULT_ADAPTER
    from nic.telemetry import shadow_summary

    return {**_DEFAULT_ADAPTER.status(), "shadow": shadow_summary()}


@app.post("/nic/recommend", dependencies=[Depends(_require_viewer)])
def nic_recommend_endpoint(body: dict) -> dict:
    """Return a structured NICRecommendation for a task request."""
    from nic.decision import NICRequest
    from nic.serving.adapter import _DEFAULT_ADAPTER

    req = NICRequest(**body)
    return _DEFAULT_ADAPTER.recommend(req).model_dump()


@app.get("/nic/shadow", dependencies=[Depends(_require_viewer)])
def nic_shadow() -> dict:
    """Return shadow-mode comparison summary between NIC and legacy routing."""
    from nic.telemetry import shadow_summary

    return shadow_summary()


class NICModeRequest(BaseModel):
    mode: str


@app.post("/nic/mode")
def nic_set_mode(body: NICModeRequest, actor: tuple[str, str] = Depends(_require_admin)) -> dict:
    """Switch NIC deployment mode (shadow | assisted | active) with RBAC audit."""
    from nic.config import set_deployment_mode

    mode = body.mode.strip().lower()
    if mode not in ("shadow", "assisted", "active"):
        raise HTTPException(status_code=400, detail="mode must be shadow, assisted, or active")
    cfg = set_deployment_mode(mode)  # type: ignore[arg-type]
    record_audit(actor[0], actor[1], "nic_mode", cfg.deployment_mode)
    return {"deployment_mode": cfg.deployment_mode}


@app.get("/nic/benchmark", dependencies=[Depends(_require_viewer)])
def nic_benchmark() -> dict:
    """Return the latest Phase 9 5-way NIC benchmark report."""
    rep_path = Path("datasets/evaluation/phase9_benchmark.json")
    if rep_path.is_file():
        return json.loads(rep_path.read_text(encoding="utf-8"))
    from nic.evaluation import run_benchmark

    return run_benchmark()


@app.get("/memory/stats", dependencies=[Depends(_require_viewer)])
def memory_summary() -> dict:
    """Return stored memory chunk counts by category."""
    by_kind = memory_stats()
    return {"total_chunks": sum(by_kind.values()), "by_kind": by_kind}


@app.get("/memory/search", dependencies=[Depends(_require_viewer)])
def search_memory(q: str = "", k: int = 4) -> dict:
    """Search shared memory chunks using hybrid TF-IDF."""
    if not q.strip():
        return {"query": q, "hits": []}
    return {"query": q, "hits": memory_search(q, k=max(1, min(k, 20)))}


class SearchRequest(BaseModel):
    query: str
    max_results: int = 6
    tier: str = "balanced"
    depth: str = "balanced"
    mode: str = "auto"


@app.post("/search", dependencies=[Depends(_require_viewer)])
def search_engine_post(body: SearchRequest) -> dict:
    """AI Search Engine: combine live web search, shared memory, and synthesized answer."""
    t0 = time.perf_counter()
    record_request()
    res = run_search(
        body.query,
        max_results=body.max_results,
        tier=body.tier,
        depth=body.depth,
        mode=body.mode,
    )
    record_latency("request_ms", (time.perf_counter() - t0) * 1000.0)
    return res


@app.post("/search/stream", dependencies=[Depends(_require_viewer)])
async def search_engine_stream(body: SearchRequest, request: Request):
    """Streaming SSE AI Search Engine with client-disconnect cancellation."""
    _DONE = object()
    t0 = time.perf_counter()
    record_request()

    async def _gen():
        it = stream_search(
            body.query,
            max_results=body.max_results,
            tier=body.tier,
            depth=body.depth,
            mode=body.mode,
        )
        try:
            while True:
                if await request.is_disconnected():
                    break
                item = await asyncio.to_thread(next, it, _DONE)
                if item is _DONE:
                    break
                kind, payload = item
                yield f"event: {kind}\ndata: {json.dumps({'data': payload}, default=str)}\n\n"
        finally:
            if hasattr(it, "close"):
                it.close()
            record_latency("request_ms", (time.perf_counter() - t0) * 1000.0)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/telemetry", dependencies=[Depends(_require_viewer)])
def telemetry() -> dict:
    """Live performance telemetry: latencies, TTFT, token usage, retries, cache & router stats."""
    snap = telemetry_snapshot()
    snap["router_outcomes"] = outcome_summary()
    snap["router_model"] = brain_status()
    return snap


@app.get("/search", dependencies=[Depends(_require_viewer)])
def search_engine_get(
    q: str = "", max_results: int = 6, tier: str = "balanced", depth: str = "balanced"
) -> dict:
    """GET variant of AI Search Engine."""
    return run_search(q, max_results=max_results, tier=tier, depth=depth)


class RefineRequest(BaseModel):
    text: str
    action: str = "improve"
    instruction: str = ""
    tier: str = "balanced"


_REFINE_PROMPTS = {
    "explain": "Explain the following content clearly with concrete intuition and no fluff:",
    "rewrite": "Rewrite the following content to be clearer, sharper, and better structured:",
    "expand": "Expand the following content with deeper reasoning, examples, and edge cases:",
    "simplify": "Simplify the following content into plain, easy-to-understand language:",
    "verify": "Critically verify the following claims, highlight assumptions, and note any gaps:",
    "bullets": "Convert the following content into clean, scannable bullet points:",
    "summarize": "Summarize the key takeaways of the following content concisely:",
    "translate": "Translate the following content clearly (default to English if mixed, or Hindi/Spanish if requested):",
    "continue": "Continue and naturally extend the following response without repeating what is already written:",
    "improve": "Improve the clarity, accuracy, and formatting of the following response:",
}


@app.post("/output/refine", dependencies=[Depends(_require_viewer)])
def refine_output(body: RefineRequest) -> dict:
    """Refine, explain, expand, simplify, verify, summarize, or continue generated output."""
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Text is required")
    guide = _REFINE_PROMPTS.get(body.action.lower(), _REFINE_PROMPTS["improve"])
    extra = f"\nAdditional instruction: {body.instruction.strip()}" if body.instruction.strip() else ""
    prompt = f"{guide}{extra}\n\nContent:\n{body.text.strip()}"
    result = ask(prompt, tier=body.tier)
    if result.startswith("LLM error:"):
        raise HTTPException(status_code=503, detail=result)
    return {"action": body.action, "result": result.strip(), "tier": body.tier}


@app.get("/metrics", dependencies=[Depends(_require_viewer)])
def metrics() -> dict:
    """Aggregate platform-level execution metrics from logs/runs.jsonl."""
    if not _LOG_FILE.is_file():
        return {
            "total_runs": 0,
            "total_tokens": 0,
            "avg_seconds": 0.0,
            "total_tool_errors": 0,
            "by_agent": {},
        }
    total_runs = total_tokens = total_errors = 0
    total_seconds = 0.0
    by_agent: dict[str, int] = {}
    for line in _LOG_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        total_runs += 1
        total_tokens += int(rec.get("tokens") or 0)
        total_seconds += float(rec.get("seconds") or 0.0)
        total_errors += int(rec.get("tool_errors") or 0)
        ag = str(rec.get("agent") or "unknown")
        by_agent[ag] = by_agent.get(ag, 0) + 1
    return {
        "total_runs": total_runs,
        "total_tokens": total_tokens,
        "avg_seconds": round(total_seconds / total_runs, 2) if total_runs else 0.0,
        "total_tool_errors": total_errors,
        "by_agent": by_agent,
    }


@app.post("/task", response_model=TaskResponse, dependencies=[Depends(_require_runner)])
def create_task(body: TaskRequest) -> TaskResponse:
    """Route the task (or run a chosen specialist directly) and return the result."""
    req_approval = body.require_approval
    if req_approval is None:
        try:
            req_approval = bool(predict_risk(body.task)["sensitive"])
        except Exception:
            req_approval = False
    task_text = body.task
    if body.depth in ("concise", "detailed"):
        task_text = (
            f"{body.task}\n\n[Response depth: {body.depth}. "
            + ("Be very simple, direct, and brief." if body.depth == "concise" else "Provide structured depth and examples.")
            + "]"
        )
    else:
        task_text = f"{body.task}\n\n[Response depth: balanced. Keep the answer simple, clear, and easy to read.]"
    if body.agent is not None:
        mod = AGENTS.get(body.agent) or get_plugin_module(body.agent)
        if mod is None:
            raise HTTPException(status_code=404, detail=f"Unknown agent: {body.agent}")
        out = mod.run(TaskState(task=task_text, agent=body.agent, require_approval=req_approval, tier=body.tier))
        return TaskResponse(
            task=body.task,
            agent=body.agent,
            result=out.get("result", ""),
            status=out.get("status", "completed"),
            approval_id=out.get("approval_id"),
        )
    return run_task(task_text, require_approval=req_approval, tier=body.tier)


@app.get("/workspace/files", dependencies=[Depends(_require_viewer)])
def workspace_files(project_id: str | None = None) -> dict:
    """List generated files inside workspace/ (or a project_id subfolder)."""
    try:
        base = project_workspace(project_id) if project_id else WORKSPACE
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    items = []
    for p in sorted(base.rglob("*")):
        if p.is_file():
            rel = str(p.relative_to(WORKSPACE)).replace("\\", "/")
            items.append({"path": rel, "bytes": p.stat().st_size})
    return {"files": items, "count": len(items)}


@app.get("/workspace/file", dependencies=[Depends(_require_viewer)])
def workspace_file(path: str, download: bool = False):
    """Read or download a generated file from workspace/."""
    try:
        target = _safe(path)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid path outside workspace")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    data = target.read_bytes()
    if download:
        safe_name = re.sub(r'["\\\r\n]', "_", target.name)
        return Response(
            content=data,
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
        )
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        img_mimes = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".gif": "image/gif",
        }
        if target.suffix.lower() in img_mimes:
            return Response(content=data, media_type=img_mimes[target.suffix.lower()])
        return {"path": path, "binary": True, "bytes": len(data)}
    return PlainTextResponse(text)


class UploadRequest(BaseModel):
    filename: str
    content_b64: str
    project_id: str | None = None


@app.post("/workspace/upload", dependencies=[Depends(_require_runner)])
def workspace_upload(body: UploadRequest) -> dict:
    """Upload a base64-encoded file safely into workspace/ (max 10 MB)."""
    import base64

    try:
        if body.project_id:
            proj_dir = project_workspace(body.project_id)
            target = (proj_dir / body.filename).resolve()
            if proj_dir not in target.parents:
                raise ValueError("Path outside project workspace")
        else:
            target = _safe(body.filename)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid path outside workspace")
    try:
        raw = base64.b64decode(body.content_b64, validate=True)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 content")
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    return {"path": str(target.relative_to(WORKSPACE)).replace("\\", "/"), "bytes": len(raw)}


@app.get("/approvals", response_model=list[ApprovalRequest], dependencies=[Depends(_require_viewer)])
def get_approvals(status: str | None = None) -> list[ApprovalRequest]:
    """List approval checkpoints, optionally filtered by status."""
    return [ApprovalRequest(**asdict(r)) for r in list_approvals(status)]


@app.post("/approvals/{approval_id}", response_model=ApprovalRequest)
def resolve_approval(
    approval_id: str,
    body: ApprovalDecision,
    actor: tuple[str, str] = Depends(_require_admin),
) -> ApprovalRequest:
    """Approve or deny a pending approval checkpoint (admin only)."""
    try:
        rec = decide_approval(approval_id, body.approved, body.note)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    record_audit(actor[0], actor[1], "approval_decision", f"{approval_id}:{rec.status}")
    return ApprovalRequest(**asdict(rec))


class PlanRequest(BaseModel):
    task: str


@app.post("/plan", response_model=PlanResponse, dependencies=[Depends(_require_runner)])
def create_plan(req: PlanRequest) -> dict:
    """Plan a multi-step goal, run agents in order, return merged answer."""
    return run_plan(req.task)


def _to_job_status(rec) -> JobStatus:
    return JobStatus(
        job_id=rec.job_id,
        mode=rec.mode,
        task=rec.task,
        status=rec.status,
        created_at=rec.created_at,
        finished_at=rec.finished_at,
        result=rec.result,
        error=rec.error,
    )


@app.post("/jobs", response_model=JobStatus, dependencies=[Depends(_require_runner)])
def create_job(req: JobRequest) -> JobStatus:
    """Submit a task or plan as an asynchronous background job."""
    rec = submit_job(req.task, mode=req.mode, require_approval=req.require_approval)
    return _to_job_status(rec)


@app.get("/jobs", response_model=list[JobStatus], dependencies=[Depends(_require_viewer)])
def get_jobs() -> list[JobStatus]:
    """List recent background jobs."""
    return [_to_job_status(r) for r in reversed(list_jobs())]


@app.get("/jobs/{job_id}", response_model=JobStatus, dependencies=[Depends(_require_viewer)])
def get_job_status(job_id: str) -> JobStatus:
    """Get the status and result of a background job."""
    rec = get_job(job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Unknown job_id: {job_id}")
    return _to_job_status(rec)


@app.post("/jobs/{job_id}/cancel", response_model=JobStatus, dependencies=[Depends(_require_runner)])
def cancel_job_route(job_id: str) -> JobStatus:
    """Cancel a queued or running background job."""
    try:
        rec = cancel_job(job_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _to_job_status(rec)


@app.get("/jobs/{job_id}/stream", dependencies=[Depends(_require_viewer)])
async def stream_job(job_id: str):
    """Stream Server-Sent Events (SSE) for a background job until completion."""
    if get_job(job_id) is None:
        raise HTTPException(status_code=404, detail=f"Unknown job_id: {job_id}")

    async def _events():
        sent_idx = 0
        while True:
            rec = get_job(job_id)
            if rec is None:
                break
            ev_list = list(getattr(rec, "events", []) or [])
            while sent_idx < len(ev_list):
                yield f"event: progress\ndata: {json.dumps(ev_list[sent_idx], default=str)}\n\n"
                sent_idx += 1
            payload = _to_job_status(rec).model_dump()
            yield f"data: {json.dumps(payload, default=str)}\n\n"
            if rec.status in ("completed", "failed", "cancelled"):
                break
            await asyncio.sleep(0.2)

    return StreamingResponse(_events(), media_type="text/event-stream")


@app.post("/admin/cleanup", dependencies=[Depends(_require_admin)])
def admin_cleanup(max_age_days: int = 30) -> dict:
    """Prune old run log entries according to retention policy."""
    return {"logs": prune_logs(max_age_days=max(1, int(max_age_days)))}


@app.get("/plugins", dependencies=[Depends(_require_viewer)])
def plugins_list() -> dict:
    """List dynamically loaded custom agent plugins."""
    items = list_plugins()
    return {"plugins": items, "count": len(items)}


@app.get("/cie/metrics", dependencies=[Depends(_require_viewer)])
def cie_metrics() -> dict:
    """Return Context Intelligence Engine (CIE) token, compression, and cost metrics."""
    from cie import get_cie_metrics

    return get_cie_metrics().snapshot()


@app.get("/cie/profiles", dependencies=[Depends(_require_viewer)])
def cie_profiles() -> dict:
    """Return configured CIE context profiles for all specialist agents."""
    from cie import list_agent_profiles

    return {"profiles": list_agent_profiles()}


class OrchestrateV2Request(BaseModel):
    task: str
    has_attachments: bool = False
    idempotency_key: str | None = None


@app.post("/v2/orchestrate", dependencies=[Depends(_require_runner)])
async def orchestrate_v2(body: OrchestrateV2Request) -> dict:
    """Run NETRA 2.0 pipeline (NIC -> NMO -> Async ExecutionEngine)."""
    if not body.task.strip():
        raise HTTPException(status_code=400, detail="task is required")
    from core.execution_engine import ExecutionEngine
    from nmo import get_nmo_engine

    plan = get_nmo_engine().build_plan(body.task, has_attachments=body.has_attachments)
    result = await ExecutionEngine().execute_plan(plan, idempotency_key=body.idempotency_key)
    return {"plan": plan.model_dump(), **result}


@app.post("/v2/orchestrate/stream", dependencies=[Depends(_require_runner)])
async def orchestrate_v2_stream(body: OrchestrateV2Request):
    """Stream NETRA 2.0 orchestration events via SSE."""
    from core.streaming import stream_orchestration

    return StreamingResponse(
        stream_orchestration(body.task, has_attachments=body.has_attachments, idempotency_key=body.idempotency_key),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/v2/models", dependencies=[Depends(_require_viewer)])
def models_v2() -> dict:
    """Return ModelRegistry catalog and ModelGateway circuit-breaker health."""
    from core.model_gateway import get_model_gateway

    return get_model_gateway().health_status()


@app.get("/v2/observability", dependencies=[Depends(_require_viewer)])
def observability_v2() -> dict:
    """Return NETRA 2.0 p50/p95/p99 latency, token, cost, cache, and failure metrics."""
    from core.observability import get_observability

    return get_observability().snapshot()


@app.get("/v2/tools", dependencies=[Depends(_require_viewer)])
def tools_v2() -> dict:
    """Return centralized ToolRegistry schemas, permissions, and limits."""
    from core.tool_registry import get_tool_registry

    return {"tools": get_tool_registry().list_tools()}


@app.get("/v2/resources", dependencies=[Depends(_require_viewer)])
def resources_v2() -> dict:
    """Return AdaptiveResourceManager concurrency, backpressure, and cost state."""
    from core.resource_manager import get_resource_manager

    return get_resource_manager().snapshot()


class AutonomousRequest(BaseModel):
    goal: str
    domain: str = "software"
    max_iterations: int = 3


@app.post("/v2/autonomous", dependencies=[Depends(_require_runner)])
async def autonomous_v2(body: AutonomousRequest) -> dict:
    """Run bounded Plan -> Execute -> Test -> Evaluate -> Correct autonomous loop."""
    from nmo.autonomous_loop import AutonomousExecutor

    if not body.goal.strip():
        raise HTTPException(status_code=400, detail="goal is required")
    return await AutonomousExecutor(max_iterations=body.max_iterations).run(body.goal, domain=body.domain)


@app.post("/v2/jobs/{job_id}/pause", response_model=JobStatus, dependencies=[Depends(_require_runner)])
def pause_job_route(job_id: str) -> JobStatus:
    """Pause a durable background job while preserving checkpoints."""
    from core.jobs import pause_job

    try:
        return _to_job_status(pause_job(job_id))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/v2/jobs/{job_id}/resume", response_model=JobStatus, dependencies=[Depends(_require_runner)])
def resume_job_route(job_id: str) -> JobStatus:
    """Resume a paused or interrupted durable background job."""
    from core.jobs import resume_job

    try:
        return _to_job_status(resume_job(job_id))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


class RAGUploadRequest(BaseModel):
    filename: str
    content_b64: str
    namespace: str = "knowledge_rag"
    tags: list[str] = []


class RAGSearchRequest(BaseModel):
    query: str
    agent_id: str = "research"
    top_k: int = 5


@app.post("/rag/upload", dependencies=[Depends(_require_runner)])
def rag_upload(body: RAGUploadRequest) -> dict:
    """Ingest a document into persistent Hybrid RAG storage with secret & duplicate checks."""
    import base64
    from rag import extract_and_link_entities, get_rag_store
    from rag.ingestion import parse_document_bytes

    try:
        raw = base64.b64decode(body.content_b64, validate=True)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 content")
    ns = body.namespace if body.namespace in ("conversation_memory", "knowledge_rag", "project_rag") else "knowledge_rag"
    try:
        doc, is_dup = get_rag_store().ingest_bytes(filename=body.filename, raw=raw, namespace=ns, tags=body.tags)  # type: ignore[arg-type]
        if not is_dup:
            _, clean = parse_document_bytes(body.filename, raw)
            extract_and_link_entities(doc.doc_id, doc.filename, clean)
        return {"document": doc.model_dump(), "duplicate": is_dup}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/rag/documents", dependencies=[Depends(_require_viewer)])
def rag_list_documents(namespace: str | None = None) -> dict:
    """List indexed RAG documents across namespaces."""
    from rag import get_rag_store

    ns = namespace if namespace in ("conversation_memory", "knowledge_rag", "project_rag") else None
    docs = [d.model_dump() for d in get_rag_store().list_documents(namespace=ns)]  # type: ignore[arg-type]
    return {"documents": docs, "count": len(docs)}


@app.delete("/rag/documents/{doc_id}", dependencies=[Depends(_require_runner)])
def rag_delete_document(doc_id: str) -> dict:
    """Delete an indexed RAG document and its chunks."""
    from rag import get_rag_store

    ok = get_rag_store().delete_document(doc_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True, "doc_id": doc_id}


@app.post("/rag/search", dependencies=[Depends(_require_viewer)])
def rag_search(body: RAGSearchRequest) -> dict:
    """Run decision-gated Hybrid Agentic RAG retrieval with citations."""
    from rag import agentic_retrieve

    return agentic_retrieve(body.query, agent_id=body.agent_id, top_k=max(1, min(body.top_k, 15))).model_dump()


@app.post("/rag/index-project", dependencies=[Depends(_require_admin)])
def rag_index_project() -> dict:
    """Incrementally index repository files into project_rag."""
    from rag import index_project_files

    return index_project_files()


@app.get("/rag/metrics", dependencies=[Depends(_require_viewer)])
def rag_metrics() -> dict:
    """Return RAG embedding, retrieval, cache, and document metrics."""
    from rag import get_embedding_service, get_hybrid_retriever, get_rag_store

    docs = get_rag_store().list_documents()
    return {
        "document_count": len(docs),
        "store_version": get_rag_store().version,
        "embeddings": get_embedding_service().stats(),
        "retriever": get_hybrid_retriever().stats(),
    }


@app.post("/plugins/reload", dependencies=[Depends(_require_admin)])
def plugins_reload() -> dict:
    """Reload custom agent plugins from plugins/."""
    load_plugins()
    items = list_plugins()
    return {"plugins": items, "count": len(items)}


class ScheduleRequest(BaseModel):
    name: str
    task: str
    mode: str = "plan"
    cron: str = "daily"


@app.get("/schedules", dependencies=[Depends(_require_viewer)])
def schedules_list() -> dict:
    """List saved automation schedules."""
    return {"schedules": list_schedules()}


@app.post("/schedules", dependencies=[Depends(_require_runner)])
def schedules_create(body: ScheduleRequest) -> dict:
    """Create a saved automation schedule."""
    return create_schedule(body.name, body.task, mode=body.mode, cron=body.cron)


@app.post("/schedules/{schedule_id}/run", dependencies=[Depends(_require_runner)])
def schedules_run(schedule_id: str) -> dict:
    """Trigger a saved schedule immediately as a background job."""
    try:
        return trigger_schedule(schedule_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.delete("/schedules/{schedule_id}", dependencies=[Depends(_require_admin)])
def schedules_delete(schedule_id: str) -> dict:
    """Delete a saved schedule."""
    if not delete_schedule(schedule_id):
        raise HTTPException(status_code=404, detail=f"Unknown schedule_id: {schedule_id}")
    return {"deleted": schedule_id}


class TemplateRequest(BaseModel):
    name: str
    task: str
    mode: str = "plan"
    agents: list[str] = []


@app.get("/templates", dependencies=[Depends(_require_viewer)])
def templates_list() -> dict:
    """List built-in and saved reusable workflow templates."""
    return {"templates": list_templates()}


@app.post("/templates", dependencies=[Depends(_require_runner)])
def templates_save(body: TemplateRequest) -> dict:
    """Save a reusable workflow template."""
    return save_template(body.name, body.task, mode=body.mode, agents=body.agents)


@app.delete("/templates/{template_id}", dependencies=[Depends(_require_admin)])
def templates_delete(template_id: str) -> dict:
    """Delete a user-saved workflow template."""
    if not delete_template(template_id):
        raise HTTPException(status_code=404, detail=f"Unknown or built-in template_id: {template_id}")
    return {"deleted": template_id}


class WebhookPayload(BaseModel):
    task: str = ""
    template_id: str = ""
    mode: str = "plan"


async def _authorize_webhook(
    request: Request,
    x_webhook_signature: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> tuple[str, str]:
    """Authenticate webhook via HMAC-SHA256 signature (NETRA_WEBHOOK_SECRET) or RBAC runner key."""
    cfg = get_settings()
    if cfg.webhook_secret and x_webhook_signature:
        raw_body = await request.body()
        expected = hmac.new(
            cfg.webhook_secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        sig = x_webhook_signature.strip()
        if sig.startswith("sha256="):
            sig = sig[7:]
        if not secrets.compare_digest(sig.lower(), expected.lower()):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
        return "webhook_hmac", "runner"
    return _require_runner(x_api_key=x_api_key, authorization=authorization)


@app.post("/webhooks/{hook_name}")
def webhook_trigger(
    hook_name: str,
    body: WebhookPayload,
    actor: tuple[str, str] = Depends(_authorize_webhook),
) -> dict:
    """Trigger a NETRA task, plan, or workflow template from an external webhook."""
    task_text = body.task.strip()
    mode = body.mode
    if body.template_id:
        tpl = next((t for t in list_templates() if t["template_id"] == body.template_id), None)
        if tpl is None:
            raise HTTPException(status_code=404, detail=f"Unknown template_id: {body.template_id}")
        task_text = tpl["task"]
        mode = tpl["mode"]
    if not task_text:
        raise HTTPException(status_code=400, detail="Provide 'task' or 'template_id'")
    job = submit_job(task_text, mode=mode)
    record_audit(actor[0], actor[1], "webhook_trigger", f"{hook_name}:{job.job_id}")
    return {"hook": hook_name, "job_id": job.job_id, "status": job.status, "mode": mode}


@app.get("/admin/audit", dependencies=[Depends(_require_admin)])
def admin_audit(limit: int = 100) -> dict:
    """Return recent RBAC audit log entries (admin only)."""
    return {"entries": list_audit(limit=limit)}


@app.get("/admin/migrations", dependencies=[Depends(_require_admin)])
def admin_migrations() -> dict:
    """Return applied and pending database schema migrations."""
    return migration_status()


@app.post("/admin/migrate")
def admin_migrate(actor: tuple[str, str] = Depends(_require_admin)) -> dict:
    """Apply pending database schema migrations (admin only)."""
    applied = run_migrations()
    record_audit(actor[0], actor[1], "run_migrations", str(applied))
    return {"applied": applied, **migration_status()}