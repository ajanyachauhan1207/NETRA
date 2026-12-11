"""Configurable Context Profiles for every NETRA specialist agent."""

import os
from cie.schemas import AgentContextProfile

_DEFAULT_PROFILES: dict[str, AgentContextProfile] = {
    "research": AgentContextProfile(
        agent_id="research",
        agent_role="Knowledge discovery, web/arXiv synthesis, and cited fact-finding",
        required_categories=["task_input", "memory_recall", "handoff"],
        excluded_categories=["tool_results"],
        token_budget=2200,
        retrieval_priority=[
            "task_input",
            "handoff",
            "memory_recall",
            "knowledge_graph",
            "historical_findings",
            "project_state",
        ],
        output_schema="StructuredAgentResult[citations,summary]",
        memory_permissions={"global": "read", "agent": "read_write", "task": "read_write"},
    ),
    "code": AgentContextProfile(
        agent_id="code",
        agent_role="Software engineering, file edits, debugging, and Python execution",
        required_categories=["task_input", "architecture", "constraints", "artifacts"],
        excluded_categories=["knowledge_graph"],
        token_budget=3200,
        retrieval_priority=[
            "task_input",
            "artifacts",
            "handoff",
            "architecture",
            "constraints",
            "tool_results",
            "reusable_outputs",
        ],
        output_schema="StructuredAgentResult[artifacts,tool_calls]",
        memory_permissions={"global": "read", "agent": "read_write", "task": "read_write"},
    ),
    "data": AgentContextProfile(
        agent_id="data",
        agent_role="Dataset inspection, cleaning, EDA, feature engineering, and charts",
        required_categories=["task_input", "artifacts", "constraints"],
        excluded_categories=["security_policy"],
        token_budget=2600,
        retrieval_priority=[
            "task_input",
            "artifacts",
            "handoff",
            "tool_results",
            "reusable_outputs",
            "constraints",
        ],
        output_schema="StructuredAgentResult[artifacts,metrics]",
        memory_permissions={"global": "read", "agent": "read_write", "task": "read_write"},
    ),
    "ml": AgentContextProfile(
        agent_id="ml",
        agent_role="Model training, cross-validation, tuning, and explainability",
        required_categories=["task_input", "artifacts", "handoff"],
        excluded_categories=["security_policy"],
        token_budget=2800,
        retrieval_priority=[
            "task_input",
            "handoff",
            "artifacts",
            "reusable_outputs",
            "historical_findings",
            "constraints",
        ],
        output_schema="StructuredAgentResult[artifacts,metrics]",
        memory_permissions={"global": "read", "agent": "read_write", "task": "read_write"},
    ),
    "vision": AgentContextProfile(
        agent_id="vision",
        agent_role="Visual OCR, diagram/chart inspection, and structured extraction",
        required_categories=["task_input", "artifacts"],
        excluded_categories=["architecture", "security_policy"],
        token_budget=2000,
        retrieval_priority=[
            "task_input",
            "artifacts",
            "handoff",
            "reusable_outputs",
        ],
        output_schema="StructuredAgentResult[extracted_data]",
        memory_permissions={"global": "read", "agent": "read", "task": "read_write"},
    ),
    "deploy": AgentContextProfile(
        agent_id="deploy",
        agent_role="Containerization, CI/CD, health checks, and runtime config",
        required_categories=["task_input", "architecture", "constraints", "artifacts"],
        excluded_categories=["memory_recall"],
        token_budget=2600,
        retrieval_priority=[
            "task_input",
            "architecture",
            "constraints",
            "handoff",
            "artifacts",
            "security_policy",
        ],
        output_schema="StructuredAgentResult[artifacts,health]",
        memory_permissions={"global": "read", "agent": "read_write", "task": "read_write"},
    ),
    "security": AgentContextProfile(
        agent_id="security",
        agent_role="Secret scanning, AST/dependency risk analysis, and policy auditing",
        required_categories=["task_input", "security_policy", "constraints", "artifacts"],
        excluded_categories=[],
        token_budget=2800,
        retrieval_priority=[
            "task_input",
            "security_policy",
            "constraints",
            "handoff",
            "artifacts",
            "architecture",
        ],
        output_schema="StructuredAgentResult[findings,severity]",
        memory_permissions={"global": "read", "agent": "read_write", "task": "read"},
    ),
}

_FALLBACK_PROFILE = AgentContextProfile(
    agent_id="default",
    agent_role="General NETRA specialist agent",
    required_categories=["task_input"],
    excluded_categories=[],
    token_budget=2400,
    retrieval_priority=["task_input", "handoff", "artifacts", "memory_recall", "constraints"],
    output_schema="StructuredAgentResult",
    memory_permissions={"global": "read", "agent": "read", "task": "read_write"},
)


def get_agent_profile(agent_id: str) -> AgentContextProfile:
    """Return the configured AgentContextProfile, honoring NETRA_CIE_BUDGET_<AGENT> overrides."""
    key = (agent_id or "default").strip().lower()
    base = _DEFAULT_PROFILES.get(key)
    prof = base.model_copy(deep=True) if base else _FALLBACK_PROFILE.model_copy(update={"agent_id": key})
    env_key = f"NETRA_CIE_BUDGET_{key.upper()}"
    raw_budget = os.getenv(env_key) or os.getenv("NETRA_CIE_DEFAULT_BUDGET")
    if raw_budget:
        try:
            prof.token_budget = max(256, int(raw_budget))
        except ValueError:
            pass
    return prof


def list_agent_profiles() -> dict[str, dict]:
    """Return all registered agent profiles as serializable dictionaries."""
    return {aid: get_agent_profile(aid).model_dump() for aid in _DEFAULT_PROFILES}
