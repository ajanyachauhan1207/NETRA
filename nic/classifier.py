"""Hybrid NIC — Neural Intelligence Classifier (0 LLM calls by default)."""

import re
from typing import Literal
from pydantic import BaseModel, Field

ExecutionStrategy = Literal["DIRECT", "PARALLEL", "SEQUENTIAL", "HYBRID"]
Complexity = Literal["low", "medium", "high"]

_TOOL_HINTS = (
    "search", "latest", "file", "csv", "dataset", "train", "model", "scan",
    "audit", "docker", "run", "execute", "test", "image", "screenshot", "pdf", "ocr",
)
_VISION_HINTS = (".png", ".jpg", ".jpeg", ".webp", ".pdf", "screenshot", "image", "diagram", "chart", "ocr", "audio")
_PARALLEL_HINTS = (" and ", " also ", " simultaneously ", " in parallel ")
_SEQUENTIAL_HINTS = (" then ", " after ", " based on ", " using the ", " deploy ", " evaluate ")


class NICClassification(BaseModel):
    """Validated structured output from NIC."""

    intent: str
    category: str
    complexity: Complexity
    tools_required: bool
    multimodal_required: bool
    estimated_agents: list[str] = Field(default_factory=list)
    execution_strategy: ExecutionStrategy
    latency_budget_ms: int
    confidence: float = 0.8


def classify_request(task: str, has_attachments: bool = False) -> NICClassification:
    """Classify request using deterministic rules + lightweight local neural router (0 LLM calls)."""
    low = (task or "").strip().lower()
    multimodal = has_attachments or any(h in low for h in _VISION_HINTS)
    tools_req = multimodal or any(h in low for h in _TOOL_HINTS)

    intent = "general_qa"
    category = "research"
    agents: list[str] = []
    conf = 0.78

    try:
        from core.neural_router import predict_execution_strategy, predict_workflow

        strat = predict_execution_strategy(task)
        intent = str(strat.get("intent") or "general_qa")
        category = str(strat.get("agent") or "research")
        conf = float(strat.get("confidence") or 0.75)
        if strat.get("multi_agent"):
            wf = predict_workflow(task) or []
            agents = [str(s["agent"]) for s in wf if s.get("agent")]
        if not agents and category:
            agents = [category]
    except Exception:
        agents = ["vision" if multimodal else "research"]

    if multimodal and "vision" not in agents:
        agents = ["vision", *agents]

    # Deduplicate preserving order
    dedup_agents: list[str] = []
    for a in agents:
        if a not in dedup_agents:
            dedup_agents.append(a)
    if not dedup_agents:
        dedup_agents = ["research"]

    words = len(re.findall(r"\w+", low))
    has_par = any(h in low for h in _PARALLEL_HINTS)
    has_seq = any(h in low for h in _SEQUENTIAL_HINTS)

    if len(dedup_agents) == 1 and not tools_req and words <= 18:
        strategy: ExecutionStrategy = "DIRECT"
        complexity: Complexity = "low"
        budget_ms = 8_000
    elif len(dedup_agents) > 1 and has_par and has_seq:
        strategy = "HYBRID"
        complexity = "high"
        budget_ms = 45_000
    elif len(dedup_agents) > 1 and has_par and not has_seq:
        strategy = "PARALLEL"
        complexity = "medium"
        budget_ms = 25_000
    elif len(dedup_agents) > 1:
        strategy = "SEQUENTIAL"
        complexity = "high"
        budget_ms = 40_000
    else:
        strategy = "DIRECT" if not tools_req else "SEQUENTIAL"
        complexity = "medium" if words > 10 or tools_req else "low"
        budget_ms = 20_000 if tools_req else 10_000

    return NICClassification(
        intent=intent,
        category=category,
        complexity=complexity,
        tools_required=tools_req,
        multimodal_required=multimodal,
        estimated_agents=dedup_agents,
        execution_strategy=strategy,
        latency_budget_ms=budget_ms,
        confidence=round(conf, 4),
    )
