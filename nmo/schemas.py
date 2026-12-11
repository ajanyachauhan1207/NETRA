"""Typed orchestration contracts for NMO (Neural Model Orchestrator)."""

from typing import Literal
from pydantic import BaseModel, Field

from nic.classifier import ExecutionStrategy, NICClassification

TaskExecutionState = Literal["PENDING", "RUNNING", "COMPLETED", "FAILED", "TIMED_OUT", "CANCELLED"]


class PlanNode(BaseModel):
    """Single executable unit in an NMO execution DAG."""

    node_id: str
    agent_id: str
    instruction: str
    depends_on: list[str] = Field(default_factory=list)
    model_id: str = ""
    provider: str = "openrouter"
    token_budget: int = 2400
    timeout_s: float = 30.0


class BudgetAllocation(BaseModel):
    """Resource budgets allocated by NMO for a request."""

    total_token_budget: int = 16_000
    overall_deadline_s: float = 60.0
    max_concurrent_agents: int = 4
    max_model_calls: int = 12
    max_retries: int = 2


class ExecutionPlan(BaseModel):
    """Complete NMO orchestration plan produced for ExecutionEngine."""

    task_id: str
    task: str
    classification: NICClassification
    strategy: ExecutionStrategy
    nodes: list[PlanNode] = Field(default_factory=list)
    stages: list[list[str]] = Field(default_factory=list)
    budgets: BudgetAllocation = Field(default_factory=BudgetAllocation)
    requires_synthesis: bool = False
    selected_model_id: str = ""
    fallback_model_id: str = ""


class NodeResult(BaseModel):
    """Execution outcome for a single PlanNode."""

    node_id: str
    agent_id: str
    state: TaskExecutionState
    output: str = ""
    artifact_ids: list[str] = Field(default_factory=list)
    tokens: int = 0
    latency_ms: float = 0.0
    error: str = ""
    model_id: str = ""
