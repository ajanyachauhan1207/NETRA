"""Agent Context Router: central build_agent_context(), expand_agent_context(), and handoff builder."""

import logging
import uuid

from cie.budget import allocate_item_budgets, compute_effective_budget
from cie.cache import ContextCacheManager, get_context_cache
from cie.classifier import classify_task_context
from cie.compressor import compress_context_items
from cie.dedup import deduplicate_context
from cie.memory_layers import ContextMemoryStore, get_memory_store, scrub_credentials
from cie.metrics import get_cie_metrics
from cie.profiles import get_agent_profile
from cie.retrieval import retrieve_context_candidates
from cie.schemas import (
    AgentHandoff,
    ContextExpansionRequest,
    ContextItem,
    ContextPackage,
    estimate_tokens,
)
from cie.scorer import score_context_items
from cie.validator import validate_context_package

_LOG = logging.getLogger("netra.cie")


def _render_context(items: list[ContextItem], task: str) -> str:
    """Render minimal structured context block followed by the assigned task."""
    if not items:
        return task
    lines = ["[CIE Context]"]
    for it in items:
        lines.append(f"- ({it.category}/{it.layer}) {it.content}")
    lines.append("")
    lines.append(f"[Assigned Task]\n{task}")
    return "\n".join(lines)


def build_agent_context(
    *,
    agent_id: str,
    task: str,
    task_id: str | None = None,
    handoffs: list[AgentHandoff] | None = None,
    store: ContextMemoryStore | None = None,
    cache: ContextCacheManager | None = None,
    use_cache: bool = True,
) -> ContextPackage:
    """Dynamically construct the smallest sufficiently complete ContextPackage for an agent."""
    tid = task_id or uuid.uuid4().hex[:12]
    mem_store = store or get_memory_store()
    ctx_cache = cache or get_context_cache()
    profile = get_agent_profile(agent_id)
    handoff_sig = "|".join(f"{h.source_agent}:{h.version}:{len(h.key_findings)}" for h in (handoffs or []))
    cache_key = ctx_cache.make_key(profile.agent_id, task, handoff_sig)

    if use_cache:
        cached = ctx_cache.get(cache_key, mem_store.version)
        if cached is not None:
            get_cie_metrics().record_context_build(
                agent_id=profile.agent_id,
                raw_tokens=cached.raw_tokens,
                compressed_tokens=cached.compressed_tokens,
                cache_hit=True,
                validation_passed=cached.validation_passed,
            )
            return cached

    # 1-2. Classify task & determine required context categories
    cls = classify_task_context(task, profile, has_handoffs=bool(handoffs))
    categories = cls["categories"]

    # 3. Retrieve relevant information across isolated layers + NETRA stores
    candidates, used_handoffs = retrieve_context_candidates(
        task=task,
        task_id=tid,
        profile=profile,
        categories=categories,
        store=mem_store,
        extra_handoffs=handoffs,
    )
    raw_tokens = estimate_tokens(task) + sum(it.tokens for it in candidates)

    # 4. Rank by relevance
    ranked = score_context_items(task, candidates, profile)

    # 5. Remove redundant information
    deduped, _ = deduplicate_context(ranked)

    # 6-7. Allocate dynamic token budget & compress without losing critical details
    eff_budget = compute_effective_budget(profile, cls["complexity"], estimate_tokens(task))
    ctx_budget = max(120, eff_budget - estimate_tokens(task) - 24)
    selected, item_budgets = allocate_item_budgets(deduped, ctx_budget, profile)
    compressed_items = compress_context_items(selected, item_budgets, query=task)

    rendered = _render_context(compressed_items, task)
    comp_tokens = estimate_tokens(rendered)
    ratio = round(comp_tokens / raw_tokens, 4) if raw_tokens > 0 else 1.0

    # 8. Validate completeness & safety
    passed, warnings = validate_context_package(
        task=task,
        profile=profile,
        items=compressed_items,
        rendered_context=rendered,
        token_budget=eff_budget,
    )

    # 9. Return structured ContextPackage
    pkg = ContextPackage(
        task_id=tid,
        agent_id=profile.agent_id,
        task=task,
        categories_selected=categories,
        items=compressed_items,
        handoffs=used_handoffs,
        rendered_context=rendered,
        raw_tokens=raw_tokens,
        compressed_tokens=comp_tokens,
        compression_ratio=ratio,
        token_budget=eff_budget,
        validation_passed=passed,
        validation_warnings=warnings,
        cache_hit=False,
        version=mem_store.version,
    )
    if use_cache:
        ctx_cache.put(cache_key, mem_store.version, pkg)
    get_cie_metrics().record_context_build(
        agent_id=profile.agent_id,
        raw_tokens=raw_tokens,
        compressed_tokens=comp_tokens,
        cache_hit=False,
        validation_passed=passed,
    )
    _LOG.debug(
        "CIE built context agent=%s raw=%d comp=%d ratio=%.2f passed=%s",
        profile.agent_id,
        raw_tokens,
        comp_tokens,
        ratio,
        passed,
    )
    return pkg


def expand_agent_context(
    package: ContextPackage,
    req: ContextExpansionRequest,
    *,
    store: ContextMemoryStore | None = None,
) -> ContextPackage:
    """Incrementally retrieve only missing information and update an existing ContextPackage."""
    mem_store = store or get_memory_store()
    profile = get_agent_profile(package.agent_id)
    cats = req.categories or ["memory_recall", "artifacts", "handoff", "tool_results"]
    allowed_cats = [c for c in cats if c not in profile.excluded_categories]
    if not allowed_cats:
        return package

    candidates, _ = retrieve_context_candidates(
        task=req.missing_info,
        task_id=package.task_id,
        profile=profile,
        categories=allowed_cats,
        store=mem_store,
    )
    existing_hashes = {it.content_hash for it in package.items if it.content_hash}
    new_only = [it for it in candidates if it.content_hash not in existing_hashes]
    scored = score_context_items(req.missing_info, new_only, profile)
    deduped, _ = deduplicate_context(scored)
    added, item_budgets = allocate_item_budgets(deduped, req.extra_token_budget, profile)
    compressed_add = compress_context_items(added, item_budgets, query=req.missing_info)
    if not compressed_add:
        return package

    merged_items = list(package.items) + compressed_add
    rendered = _render_context(merged_items, package.task)
    added_toks = sum(it.tokens for it in compressed_add)
    get_cie_metrics().record_expansion(package.agent_id, added_toks)
    return package.model_copy(
        update={
            "items": merged_items,
            "rendered_context": rendered,
            "compressed_tokens": estimate_tokens(rendered),
            "version": mem_store.version,
        }
    )


def build_handoff(
    *,
    source_agent: str,
    dest_agent: str,
    task_id: str,
    status: str,
    answer: str,
    artifacts: list[str] | None = None,
    problems: list[str] | None = None,
    confidence: float = 0.9,
) -> AgentHandoff:
    """Create a compact, credential-scrubbed AgentHandoff from a completed step."""
    lines = [ln.strip() for ln in (answer or "").splitlines() if ln.strip()]
    findings = [scrub_credentials(ln[:220]) for ln in lines[:4]]
    return AgentHandoff(
        source_agent=source_agent,
        dest_agent=dest_agent,
        task_id=task_id,
        status=status,
        key_findings=findings,
        evidence_refs=[str(a) for a in (artifacts or [])[:8]],
        dependencies=[],
        constraints=[],
        unresolved_questions=[scrub_credentials(p) for p in (problems or [])[:3]],
        confidence=round(max(0.0, min(1.0, float(confidence))), 3),
    )
