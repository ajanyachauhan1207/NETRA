"""Dynamic Token Budget Allocator: complexity-aware budget sizing & per-item allocation."""

from cie.schemas import AgentContextProfile, ContextItem


def compute_effective_budget(profile: AgentContextProfile, complexity: str, task_tokens: int) -> int:
    """Scale agent profile token budget by task complexity while respecting hard bounds."""
    scale = {"low": 0.55, "medium": 0.80, "high": 1.0}.get(complexity, 0.80)
    scaled = int(profile.token_budget * scale)
    return max(min(profile.token_budget, task_tokens + 400), min(profile.token_budget, scaled))


def allocate_item_budgets(
    items: list[ContextItem],
    total_context_budget: int,
    profile: AgentContextProfile,
) -> tuple[list[ContextItem], dict[str, int]]:
    """Select and allocate per-item token budgets without exceeding total_context_budget."""
    if total_context_budget <= 0 or not items:
        return [], {}

    required_cats = set(profile.required_categories)
    selected: list[ContextItem] = []
    budgets: dict[str, int] = {}
    remaining = total_context_budget

    # Pass 1: Reserve minimum viable share for required/high-priority items
    for item in items:
        if remaining <= 40:
            break
        if item.tokens <= remaining:
            selected.append(item)
            budgets[item.item_id] = item.tokens
            remaining -= item.tokens
        elif item.category in required_cats or item.relevance_score >= 0.45:
            alloc = min(remaining, max(80, int(total_context_budget * 0.35)))
            selected.append(item)
            budgets[item.item_id] = alloc
            remaining -= alloc

    return selected, budgets
