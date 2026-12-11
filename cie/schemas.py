"""Typed data contracts for NETRA's Context Intelligence Engine (CIE)."""

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field

MemoryLayer = Literal["global", "agent", "task"]

ContextCategory = Literal[
    "architecture",
    "constraints",
    "project_state",
    "agent_role",
    "historical_findings",
    "specialized_knowledge",
    "reusable_outputs",
    "task_input",
    "handoff",
    "tool_results",
    "artifacts",
    "memory_recall",
    "knowledge_graph",
    "security_policy",
]


def estimate_tokens(text: str) -> int:
    """Fast, deterministic token estimator (~4 chars/token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


class ContextItem(BaseModel):
    """Single unit of retrieved, scored, or compressed context."""

    item_id: str
    category: ContextCategory
    layer: MemoryLayer
    source: str
    content: str
    tokens: int = 0
    relevance_score: float = 0.0
    content_hash: str = ""
    version: int = 1
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentContextProfile(BaseModel):
    """Per-agent configuration governing context routing, budgets, and permissions."""

    agent_id: str
    agent_role: str
    required_categories: list[ContextCategory] = Field(default_factory=list)
    excluded_categories: list[ContextCategory] = Field(default_factory=list)
    token_budget: int = 2500
    retrieval_priority: list[ContextCategory] = Field(default_factory=list)
    output_schema: str = "StructuredAgentResult"
    memory_permissions: dict[MemoryLayer, Literal["none", "read", "read_write"]] = Field(
        default_factory=lambda: {"global": "read", "agent": "read_write", "task": "read_write"}
    )


class AgentHandoff(BaseModel):
    """Standardized context-aware agent-to-agent handoff payload."""

    source_agent: str
    dest_agent: str
    task_id: str
    status: str = "ok"
    key_findings: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    confidence: float = 1.0
    version: int = 1
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ContextExpansionRequest(BaseModel):
    """Targeted request to expand an existing ContextPackage without full rebuild."""

    task_id: str
    agent_id: str
    missing_info: str
    categories: list[ContextCategory] = Field(default_factory=list)
    extra_token_budget: int = 600


class ContextPackage(BaseModel):
    """Final validated context package returned by build_agent_context()."""

    task_id: str
    agent_id: str
    task: str
    categories_selected: list[ContextCategory] = Field(default_factory=list)
    items: list[ContextItem] = Field(default_factory=list)
    handoffs: list[AgentHandoff] = Field(default_factory=list)
    rendered_context: str = ""
    raw_tokens: int = 0
    compressed_tokens: int = 0
    compression_ratio: float = 1.0
    token_budget: int = 2500
    validation_passed: bool = True
    validation_warnings: list[str] = Field(default_factory=list)
    cache_hit: bool = False
    version: int = 1
