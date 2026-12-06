"""AI Search Engine combining live web search, shared memory, and Gemini synthesis."""

from ddgs import DDGS

from core.llm import ask
from core.memory import search as memory_search


def run_search(query: str, max_results: int = 6, tier: str = "balanced") -> dict:
    """Search live web + local shared memory and synthesize a cited answer."""
    q = query.strip()
    if not q:
        return {"query": q, "answer": "", "sources": [], "tier": tier}

    n = max(1, min(int(max_results), 10))
    sources: list[dict] = []

    try:
        rows = list(DDGS().text(q, max_results=n))
        for r in rows:
            sources.append(
                {
                    "title": str(r.get("title") or "Web result"),
                    "url": str(r.get("href") or ""),
                    "snippet": str(r.get("body") or ""),
                    "source": "web",
                }
            )
    except Exception:
        pass

    try:
        mem_hits = memory_search(q, k=3)
        for h in mem_hits:
            sources.append(
                {
                    "title": f"Memory ({h.get('kind', 'chunk')})",
                    "url": "",
                    "snippet": str(h.get("text") or "")[:300],
                    "source": "memory",
                }
            )
    except Exception:
        pass

    if not sources:
        return {
            "query": q,
            "answer": "No web or memory results were returned for this query.",
            "sources": [],
            "tier": tier,
        }

    context_lines = []
    for idx, src in enumerate(sources, 1):
        loc = f" ({src['url']})" if src["url"] else ""
        context_lines.append(f"[{idx}] {src['title']}{loc}: {src['snippet']}")
    context = "\n".join(context_lines)

    prompt = (
        "You are NETRA Search Engine. Answer the user's query concisely and accurately "
        "using the numbered search results below. Cite sources inline as [1], [2], etc.\n\n"
        f"Query: {q}\n\n"
        f"Search Results:\n{context}\n\n"
        "Answer:"
    )

    answer = ask(prompt, tier=tier)
    if not answer or answer.startswith("LLM error:"):
        answer = "\n\n".join(
            f"[{i}] {s['title']}: {s['snippet']}" for i, s in enumerate(sources[:4], 1)
        )

    return {
        "query": q,
        "answer": answer.strip(),
        "sources": sources,
        "tier": tier,
    }
