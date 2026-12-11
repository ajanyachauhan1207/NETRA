"""Context Deduplication Engine: removes exact and near-duplicate context items."""

import re
from cie.schemas import ContextItem


def _shingles(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9_.-]+", (text or "").lower())
    if len(words) < 3:
        return set(words)
    return {" ".join(words[i : i + 3]) for i in range(len(words) - 2)}


def deduplicate_context(
    items: list[ContextItem],
    jaccard_threshold: float = 0.72,
) -> tuple[list[ContextItem], int]:
    """Drop exact-hash and high-overlap near-duplicates while keeping highest-scored items."""
    kept: list[ContextItem] = []
    seen_hashes: set[str] = set()
    kept_shingles: list[set[str]] = []
    removed = 0

    for item in items:
        if item.content_hash and item.content_hash in seen_hashes:
            removed += 1
            continue
        sh = _shingles(item.content)
        is_dup = False
        if sh:
            for prev in kept_shingles:
                union = len(sh | prev)
                if union and (len(sh & prev) / union) >= jaccard_threshold:
                    is_dup = True
                    break
        if is_dup:
            removed += 1
            continue
        if item.content_hash:
            seen_hashes.add(item.content_hash)
        kept.append(item)
        kept_shingles.append(sh)

    return kept, removed
