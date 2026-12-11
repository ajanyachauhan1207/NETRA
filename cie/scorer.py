"""Context Relevance Scorer: ranks candidate items by task overlap, priority, and layer."""

import re
from cie.schemas import AgentContextProfile, ContextItem

_STOPWORDS = frozenset({"the", "and", "for", "with", "that", "this", "from", "into", "are", "was", "will", "can"})


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_.-]{2,}", (text or "").lower()) if t not in _STOPWORDS}


def score_context_items(
    task: str,
    items: list[ContextItem],
    profile: AgentContextProfile,
) -> list[ContextItem]:
    """Compute relevance_score in [0.0, 1.0+] and sort descending."""
    q_tokens = _tokenize(task)
    prio_map = {cat: idx for idx, cat in enumerate(profile.retrieval_priority)}
    n_prio = max(1, len(profile.retrieval_priority))
    required = set(profile.required_categories)

    scored: list[ContextItem] = []
    for item in items:
        c_tokens = _tokenize(item.content)
        overlap = len(q_tokens & c_tokens) / max(1, len(q_tokens)) if q_tokens else 0.0
        prio_idx = prio_map.get(item.category, n_prio)
        prio_bonus = 0.30 * (1.0 - prio_idx / n_prio)
        layer_bonus = 0.25 if item.layer == "task" else (0.15 if item.layer == "agent" else 0.05)
        req_bonus = 0.20 if item.category in required else 0.0
        recall_bonus = 0.15 * float(item.metadata.get("recall_score") or 0.0)
        total = round(min(1.5, overlap * 0.65 + prio_bonus + layer_bonus + req_bonus + recall_bonus), 4)
        scored.append(item.model_copy(update={"relevance_score": total}))

    scored.sort(key=lambda x: (x.relevance_score, -x.tokens), reverse=True)
    return scored
