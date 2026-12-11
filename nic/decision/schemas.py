"""Structured request and recommendation contracts between NIC and NETRA."""

from typing import Any, Literal
from pydantic import BaseModel, Field

from nic.config.settings import DeploymentMode

ModelTier = Literal["fast", "balanced", "pro"]
SearchStrategy = Literal["none", "targeted", "deep"]
ExecutionMode = Literal["direct", "single_agent", "multi_agent"]
ComplexityLevel = Literal["low", "medium", "high"]
ConfidenceBand = Literal["high", "medium", "low"]


class NICRequest(BaseModel):
    """Normalized input context sent to NIC for routing & resource recommendations."""

    task: str
    request_id: str | None = None
    user_role: str = "viewer"
    depth: str = "balanced"
    has_attachments: bool = False
    attachment_types: list[str] = Field(default_factory=list)
    explicit_tier: ModelTier | None = None
    explicit_agent: str | None = None
    runtime_hints: dict[str, Any] = Field(default_factory=dict)


class NICRecommendation(BaseModel):
    """Structured intelligence decision emitted by NIC (advisory or enforced by orchestrator)."""

    request_id: str | None = None
    intent: str
    agents: list[str]
    model_tier: ModelTier
    search_strategy: SearchStrategy
    needs_memory: bool
    execution_mode: ExecutionMode
    complexity: ComplexityLevel
    predicted_latency_ms: float
    predicted_tokens: int
    confidence: float
    confidence_band: ConfidenceBand
    uncertainty: dict[str, float | bool] = Field(default_factory=dict)
    explanation: str
    fallback_recommendation: str
    deployment_mode: DeploymentMode
    model_version: str
    routing_latency_ms: float = 0.0
