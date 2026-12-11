"""Task Context Classifier: determines required context categories & complexity."""

import re
from cie.schemas import AgentContextProfile, ContextCategory

_CATEGORY_HINTS: dict[ContextCategory, tuple[str, ...]] = {
    "architecture": ("architecture", "fastapi", "endpoint", "module", "refactor", "docker", "deploy", "api"),
    "constraints": ("constraint", "policy", "approval", "safe", "limit", "budget", "rule", "must"),
    "project_state": ("status", "progress", "state", "current", "existing", "repo", "codebase"),
    "artifacts": (".csv", ".py", ".png", ".jpg", ".pdf", "file", "model", "dockerfile", "chart", "artifact"),
    "memory_recall": ("remember", "previous", "past", "history", "recall", "earlier", "before", "compare"),
    "knowledge_graph": ("relationship", "entity", "graph", "connected", "depends"),
    "security_policy": ("secret", "key", "token", "auth", "rbac", "vulnerab", "audit", "security", "scan"),
    "tool_results": ("output", "error", "traceback", "exit=", "log", "result", "test"),
    "handoff": ("step", "earlier", "previous", "from ", "pipeline", "next"),
}

_HIGH_COMPLEXITY_HINTS = ("compare", "pipeline", "multi", "end-to-end", "refactor", "audit", "optimize", "benchmark")


def classify_task_context(
    task: str,
    profile: AgentContextProfile,
    has_handoffs: bool = False,
) -> dict:
    """Classify task complexity and select allowed, task-relevant context categories."""
    low = (task or "").lower()
    excluded = set(profile.excluded_categories)
    selected: list[ContextCategory] = []

    def _add(cat: ContextCategory) -> None:
        if cat not in excluded and cat not in selected:
            selected.append(cat)

    for cat in profile.required_categories:
        _add(cat)
    _add("agent_role")
    if has_handoffs:
        _add("handoff")

    for cat, hints in _CATEGORY_HINTS.items():
        if any(h in low for h in hints):
            _add(cat)

    words = len(re.findall(r"\w+", low))
    if words >= 24 or sum(1 for h in _HIGH_COMPLEXITY_HINTS if h in low) >= 2:
        complexity = "high"
    elif words <= 7:
        complexity = "low"
    else:
        complexity = "medium"

    return {
        "categories": selected,
        "complexity": complexity,
        "needs_memory_recall": "memory_recall" in selected,
        "needs_knowledge_graph": "knowledge_graph" in selected,
    }
