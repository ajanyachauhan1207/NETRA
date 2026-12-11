"""Context Retrieval Engine: gathers candidate context items across isolated layers & NETRA stores."""

import hashlib
from core import knowledge_graph, memory
from cie.memory_layers import ContextMemoryStore, scrub_credentials
from cie.schemas import (
    AgentContextProfile,
    AgentHandoff,
    ContextCategory,
    ContextItem,
    estimate_tokens,
)


def _handoff_to_item(h: AgentHandoff, version: int) -> ContextItem:
    parts = [f"Handoff {h.source_agent}->{h.dest_agent} [{h.status}, conf={h.confidence:.2f}]:"]
    if h.key_findings:
        parts.append("Findings: " + "; ".join(h.key_findings[:5]))
    if h.evidence_refs:
        parts.append("Evidence: " + ", ".join(h.evidence_refs[:6]))
    if h.dependencies:
        parts.append("Deps: " + ", ".join(h.dependencies[:4]))
    if h.constraints:
        parts.append("Constraints: " + "; ".join(h.constraints[:3]))
    if h.unresolved_questions:
        parts.append("Open: " + "; ".join(h.unresolved_questions[:3]))
    text = scrub_credentials(" | ".join(parts))
    digest = hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:16]
    return ContextItem(
        item_id=f"handoff_{h.source_agent}_{digest[:8]}",
        category="handoff",
        layer="task",
        source=f"handoff:{h.source_agent}",
        content=text,
        tokens=estimate_tokens(text),
        content_hash=digest,
        version=version,
        metadata={"source_agent": h.source_agent, "dest_agent": h.dest_agent, "confidence": h.confidence},
    )


def retrieve_context_candidates(
    *,
    task: str,
    task_id: str,
    profile: AgentContextProfile,
    categories: list[ContextCategory],
    store: ContextMemoryStore,
    extra_handoffs: list[AgentHandoff] | None = None,
    top_k_memory: int = 3,
) -> tuple[list[ContextItem], list[AgentHandoff]]:
    """Retrieve candidate ContextItems strictly filtered by permissions & categories."""
    allowed = set(categories) - set(profile.excluded_categories)
    layer_items, store_handoffs = store.read_layers(
        task_id=task_id,
        agent_id=profile.agent_id,
        profile=profile,
    )
    candidates: list[ContextItem] = [it for it in layer_items if it.category in allowed]

    if "agent_role" in allowed:
        role_txt = f"Agent {profile.agent_id}: {profile.agent_role}."
        candidates.append(
            ContextItem(
                item_id=f"role_{profile.agent_id}",
                category="agent_role",
                layer="agent",
                source="profile",
                content=role_txt,
                tokens=estimate_tokens(role_txt),
                content_hash=hashlib.sha256(role_txt.encode()).hexdigest()[:16],
                version=store.version,
            )
        )

    all_handoffs = list(store_handoffs) + list(extra_handoffs or [])
    if "handoff" in allowed:
        for h in all_handoffs:
            if h.dest_agent in (profile.agent_id, "*", "any"):
                candidates.append(_handoff_to_item(h, store.version))

    if "memory_recall" in allowed and profile.memory_permissions.get("global", "none") != "none":
        try:
            hits = memory.search(task, k=top_k_memory)
            for idx, hit in enumerate(hits):
                txt = scrub_credentials(str(hit.get("text") or "").strip())
                if not txt:
                    continue
                digest = hashlib.sha256(txt.encode("utf-8", errors="ignore")).hexdigest()[:16]
                candidates.append(
                    ContextItem(
                        item_id=f"mem_{idx}_{digest[:8]}",
                        category="memory_recall",
                        layer="global",
                        source=f"memory:{hit.get('kind', 'chunk')}",
                        content=txt,
                        tokens=estimate_tokens(txt),
                        content_hash=digest,
                        version=store.version,
                        metadata={"recall_score": hit.get("score", 0.0)},
                    )
                )
        except Exception:
            pass

    if "knowledge_graph" in allowed and profile.memory_permissions.get("global", "none") != "none":
        try:
            g_hits = knowledge_graph.query(task, limit=4)
            if g_hits:
                g_txt = scrub_credentials(
                    "; ".join(f"{e.get('src')} -[{e.get('relation')}]-> {e.get('dst')}" for e in g_hits)
                )
                digest = hashlib.sha256(g_txt.encode("utf-8", errors="ignore")).hexdigest()[:16]
                candidates.append(
                    ContextItem(
                        item_id=f"kg_{digest[:8]}",
                        category="knowledge_graph",
                        layer="global",
                        source="knowledge_graph",
                        content=g_txt,
                        tokens=estimate_tokens(g_txt),
                        content_hash=digest,
                        version=store.version,
                    )
                )
        except Exception:
            pass

    return candidates, all_handoffs
