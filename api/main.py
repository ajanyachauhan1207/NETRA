"""FastAPI app. POST /task runs one task through NETRA Core."""

import json
import secrets
import time
import uuid
from dataclasses import asdict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from core.config import get_settings

from core.jobs import cancel_job, get_job, list_jobs, submit_job
from core.knowledge_graph import summary as graph_summary
from core.memory import search as memory_search, stats_dict as memory_stats
from core.neural_router import brain_status, predict_all, predict_risk, train_from_logs
from core.models import (
    ApprovalDecision,
    ApprovalRequest,
    JobRequest,
    JobStatus,
    PlanResponse,
    TaskRequest,
    TaskResponse,
)
from core.orchestrator import run_task
from core.planner import run_plan
from core.policies import decide_approval, list_approvals

app = FastAPI(title="NETRA", version="0.1.0")

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def trace_and_timing(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-ID") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Trace-ID"] = trace_id
    response.headers["X-Process-Time-Ms"] = str(ms)
    return response


def require_api_key(
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    """Enforce NETRA_API_KEY when configured; no-op in open local dev mode."""
    expected = get_settings().api_key
    if not expected:
        return
    token = x_api_key
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


_DASHBOARD = Path(__file__).resolve().parent.parent / "apps" / "web" / "index.html"
_LOG_FILE = Path(__file__).resolve().parent.parent / "logs" / "runs.jsonl"


@app.get("/", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    """Serve the NETRA Control Center dashboard."""
    if _DASHBOARD.is_file():
        return HTMLResponse(_DASHBOARD.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>NETRA API</h1><p>Dashboard not found.</p>")


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check for the NETRA API."""
    return {"status": "ok"}


@app.get("/graph")
def graph() -> dict:
    """Return knowledge graph summary and recent entity relationships."""
    return graph_summary()


@app.get("/router/status")
def router_status() -> dict:
    """Return status and training metrics for the local MLP neural router."""
    return brain_status()


@app.post("/router/train", dependencies=[Depends(require_api_key)])
def router_train() -> dict:
    """Train or retrain the local MLP neural router (seeds + clean run logs)."""
    return train_from_logs()


@app.get("/router/predict")
def router_predict(task: str = "") -> dict:
    """Inspect all 3 Neural Orchestrator heads (agent, workflow, risk) for a prompt."""
    return predict_all(task)


@app.get("/memory/stats")
def memory_summary() -> dict:
    """Return stored memory chunk counts by category."""
    by_kind = memory_stats()
    return {"total_chunks": sum(by_kind.values()), "by_kind": by_kind}


@app.get("/memory/search")
def search_memory(q: str = "", k: int = 4) -> dict:
    """Search shared memory chunks using hybrid TF-IDF."""
    if not q.strip():
        return {"query": q, "hits": []}
    return {"query": q, "hits": memory_search(q, k=max(1, min(k, 20)))}


@app.get("/metrics")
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


@app.post("/task", response_model=TaskResponse, dependencies=[Depends(require_api_key)])
def create_task(body: TaskRequest) -> TaskResponse:
    """Route the task and return the agent result (or approval checkpoint)."""
    req_approval = body.require_approval
    if req_approval is None:
        try:
            req_approval = bool(predict_risk(body.task)["sensitive"])
        except Exception:
            req_approval = False
    return run_task(body.task, require_approval=req_approval)


@app.get("/approvals", response_model=list[ApprovalRequest], dependencies=[Depends(require_api_key)])
def get_approvals(status: str | None = None) -> list[ApprovalRequest]:
    """List approval checkpoints, optionally filtered by status."""
    return [ApprovalRequest(**asdict(r)) for r in list_approvals(status)]


@app.post("/approvals/{approval_id}", response_model=ApprovalRequest, dependencies=[Depends(require_api_key)])
def resolve_approval(approval_id: str, body: ApprovalDecision) -> ApprovalRequest:
    """Approve or deny a pending approval checkpoint."""
    try:
        rec = decide_approval(approval_id, body.approved, body.note)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return ApprovalRequest(**asdict(rec))


class PlanRequest(BaseModel):
    task: str


@app.post("/plan", response_model=PlanResponse, dependencies=[Depends(require_api_key)])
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


@app.post("/jobs", response_model=JobStatus, dependencies=[Depends(require_api_key)])
def create_job(req: JobRequest) -> JobStatus:
    """Submit a task or plan as an asynchronous background job."""
    rec = submit_job(req.task, mode=req.mode, require_approval=req.require_approval)
    return _to_job_status(rec)


@app.get("/jobs", response_model=list[JobStatus], dependencies=[Depends(require_api_key)])
def get_jobs() -> list[JobStatus]:
    """List recent background jobs."""
    return [_to_job_status(r) for r in reversed(list_jobs())]


@app.get("/jobs/{job_id}", response_model=JobStatus, dependencies=[Depends(require_api_key)])
def get_job_status(job_id: str) -> JobStatus:
    """Get the status and result of a background job."""
    rec = get_job(job_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Unknown job_id: {job_id}")
    return _to_job_status(rec)


@app.post("/jobs/{job_id}/cancel", response_model=JobStatus, dependencies=[Depends(require_api_key)])
def cancel_job_route(job_id: str) -> JobStatus:
    """Cancel a queued or running background job."""
    try:
        rec = cancel_job(job_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _to_job_status(rec)