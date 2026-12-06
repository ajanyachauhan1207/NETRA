"""Pydantic models shared by the orchestrator and the API."""

import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

# Specialist agents wired into NETRA Core.
AgentName = Literal["research", "code", "data", "ml", "vision", "deploy", "security"]


class TaskRequest(BaseModel):
    """Body of POST /task."""

    task: str = Field(..., min_length=1, description="What NETRA should do.")
    agent: str | None = Field(
        default=None,
        description="Optional specialist agent or plugin name to run directly.",
    )
    require_approval: bool | None = Field(
        default=None,
        description="Pause before sensitive tools. None lets the Neural Orchestrator decide.",
    )
    tier: str = Field(
        default="balanced",
        description="Model tier: fast, balanced, or pro.",
    )
    depth: str = Field(
        default="balanced",
        description="Response depth: concise, balanced, or detailed.",
    )


class TaskState(BaseModel):
    """State passed through the LangGraph orchestrator."""

    task: str
    agent: str | None = None
    result: str = ""
    require_approval: bool = False
    tier: str = "balanced"
    status: str = "completed"
    approval_id: str | None = None


class TaskResponse(BaseModel):
    """Result returned by POST /task."""

    task: str
    agent: str
    result: str
    status: str = "completed"
    approval_id: str | None = None


class ApprovalRequest(BaseModel):
    """Pending or resolved human approval checkpoint."""

    approval_id: str
    agent: str
    tool: str
    args: dict
    reason: str
    task: str
    status: str
    note: str = ""
    created_at: str


class ApprovalDecision(BaseModel):
    """Body of POST /approvals/{approval_id}."""

    approved: bool
    note: str = ""


class ArtifactReference(BaseModel):
    """Reference to a file or artifact produced during execution."""

    path: str
    kind: str = "file"
    description: str = ""


class ToolCallRecord(BaseModel):
    """Structured record of a single tool invocation."""

    name: str
    args: str = ""
    output_preview: str = ""
    is_error: bool = False


class Subtask(BaseModel):
    """One planned step assigned to a specialist agent."""

    step: int
    agent: str
    instruction: str


class TaskPlan(BaseModel):
    """Decomposed multi-step plan created by NETRA Core."""

    plan_id: str = Field(default_factory=_new_id)
    task: str
    subtasks: list[Subtask] = Field(default_factory=list)
    created_at: str = Field(default_factory=_now_iso)


class StructuredAgentResult(BaseModel):
    """Typed agent output contract (Blueprint Part III §10 / Part V §19)."""

    task_id: str = Field(default_factory=_new_id)
    agent: str
    status: str = "ok"
    summary: str
    evidence: list[str] = Field(default_factory=list)
    artifacts: list[ArtifactReference] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncertainty: str = ""
    recommended_next_steps: list[str] = Field(default_factory=list)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    seconds: float = 0.0
    tokens: int = 0
    created_at: str = Field(default_factory=_now_iso)


class EvaluationReport(BaseModel):
    """Typed grounding and quality report from NETRA Eval."""

    report_id: str = Field(default_factory=_new_id)
    task: str
    agent: str
    ungrounded_numbers: list[float] = Field(default_factory=list)
    ungrounded_urls: list[str] = Field(default_factory=list)
    judge_score: int | None = None
    unsupported_claims: list[str] = Field(default_factory=list)
    passed: bool = True
    created_at: str = Field(default_factory=_now_iso)


class PlanResponse(BaseModel):
    """Typed response returned by POST /plan."""

    plan_id: str = Field(default_factory=_new_id)
    task: str
    plan: list[dict]
    steps: list[dict]
    structured_steps: list[StructuredAgentResult] = Field(default_factory=list)
    final: str
    final_problems: list[str] = Field(default_factory=list)
    all_ok: bool
    created_at: str = Field(default_factory=_now_iso)


class JobRequest(BaseModel):
    """Body of POST /jobs."""

    task: str = Field(..., min_length=1)
    mode: Literal["task", "plan"] = "plan"
    require_approval: bool = False


class JobStatus(BaseModel):
    """Status and result of an async background job."""

    job_id: str
    mode: Literal["task", "plan"]
    task: str
    status: str
    created_at: str
    finished_at: str = ""
    result: dict | None = None
    error: str = ""
