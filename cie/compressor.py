"""Context Compression Engine: preserves key facts, numbers, paths, and identifiers."""

import re
from cie.schemas import ContextItem, estimate_tokens

_CRITICAL_RE = re.compile(r"(\d+(?:\.\d+)?|[A-Za-z0-9_/-]+\.[A-Za-z]{1,5}|https?://\S+|exit=\d+|FLAGGED|error|must|never)", re.I)


def compress_text(text: str, target_tokens: int, query: str = "") -> str:
    """Extractive compression keeping sentences/lines with query terms, numbers, or file paths."""
    clean = (text or "").strip()
    if not clean or estimate_tokens(clean) <= target_tokens:
        return clean

    q_words = set(re.findall(r"[a-z0-9_.-]{3,}", query.lower()))
    units = [u.strip() for u in re.split(r"(?<=[.!?])\s+|\n+", clean) if u.strip()]
    if len(units) <= 1:
        max_chars = max(60, target_tokens * 4)
        return clean[: max_chars - 3].rstrip() + "..."

    scored_units: list[tuple[float, int, str]] = []
    for idx, unit in enumerate(units):
        low = unit.lower()
        u_words = set(re.findall(r"[a-z0-9_.-]{3,}", low))
        q_hit = len(q_words & u_words)
        crit_hit = len(_CRITICAL_RE.findall(unit))
        pos_bonus = 0.5 if idx == 0 else 0.0
        score = q_hit * 2.0 + min(3, crit_hit) * 1.2 + pos_bonus
        scored_units.append((score, idx, unit))

    scored_units.sort(key=lambda t: (-t[0], t[1]))
    chosen_idx: list[int] = []
    used_tokens = 0
    for _, idx, unit in scored_units:
        utok = estimate_tokens(unit)
        if used_tokens + utok <= target_tokens or not chosen_idx:
            chosen_idx.append(idx)
            used_tokens += utok
        if used_tokens >= target_tokens:
            break

    chosen_idx.sort()
    compressed = " ".join(units[i] for i in chosen_idx)
    max_chars = max(80, target_tokens * 4)
    if len(compressed) > max_chars:
        compressed = compressed[: max_chars - 3].rstrip() + "..."
    return compressed


def compress_context_items(
    items: list[ContextItem],
    item_budgets: dict[str, int],
    query: str = "",
) -> list[ContextItem]:
    """Compress each item to its allocated token budget without discarding critical details."""
    out: list[ContextItem] = []
    for item in items:
        budget = item_budgets.get(item.item_id, item.tokens)
        if budget <= 0:
            continue
        if item.tokens <= budget:
            out.append(item)
        else:
            comp = compress_text(item.content, budget, query=query)
            out.append(item.model_copy(update={"content": comp, "tokens": estimate_tokens(comp)}))
    return out
