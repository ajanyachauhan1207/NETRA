"""Context Validation Engine: verifies completeness, isolation, and credential safety."""

import re
from core.sec_tools import SECRET_PATTERNS
from cie.schemas import AgentContextProfile, ContextCategory, ContextItem, estimate_tokens

_COMPILED_SECRETS = [re.compile(p) for p in SECRET_PATTERNS.values()]


def validate_context_package(
    *,
    task: str,
    profile: AgentContextProfile,
    items: list[ContextItem],
    rendered_context: str,
    token_budget: int,
) -> tuple[bool, list[str]]:
    """Validate context completeness, category exclusion, credential safety, and budget."""
    warnings: list[str] = []
    present_cats: set[ContextCategory] = {it.category for it in items}
    excluded = set(profile.excluded_categories)

    if not (task or "").strip():
        warnings.append("empty_task_input")

    leaked_excluded = present_cats & excluded
    if leaked_excluded:
        warnings.append(f"excluded_categories_present:{sorted(leaked_excluded)}")

    for pat in _COMPILED_SECRETS:
        if pat.search(rendered_context):
            warnings.append("potential_unredacted_secret")
            break

    rendered_toks = estimate_tokens(rendered_context)
    if rendered_toks > token_budget + 50:
        warnings.append(f"budget_exceeded:{rendered_toks}>{token_budget}")

    passed = not any(
        w.startswith(("empty_task", "excluded_categories", "potential_unredacted"))
        for w in warnings
    )
    return passed, warnings
