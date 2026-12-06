"""AI Search Engine combining live web search, Wikipedia fallback, shared memory, and Gemini synthesis."""

import re

import httpx
from ddgs import DDGS

from core.llm import ask
from core.memory import search as memory_search

_DEPTH_INSTRUCTIONS = {
    "concise": (
        "Response depth: CONCISE. Give a direct, high-signal answer in 2-5 crisp sentences or bullet points. "
        "No filler, no unnecessary introduction."
    ),
    "balanced": (
        "Response depth: BALANCED. Provide a clear, well-structured answer with useful context, "
        "short headings or bullets where helpful, and zero fluff."
    ),
    "detailed": (
        "Response depth: DETAILED. Provide a comprehensive, structured report with an Executive Summary, "
        "key findings, supporting evidence/comparisons, and a clear conclusion."
    ),
}


def _wikipedia_fallback(query: str, limit: int = 4) -> list[dict]:
    """Fetch search snippets from Wikipedia API if DDGS returns empty."""
    try:
        r = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "format": "json",
                "srlimit": limit,
            },
            headers={"User-Agent": "NETRA-Search/0.1"},
            timeout=8,
        )
        r.raise_for_status()
        items = r.json().get("query", {}).get("search", [])
        out = []
        for item in items:
            title = str(item.get("title") or "")
            snippet = re.sub(r"<[^>]+>", "", str(item.get("snippet") or "")).strip()
            url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}" if title else ""
            if title:
                out.append(
                    {
                        "title": f"{title} — Wikipedia",
                        "url": url,
                        "snippet": snippet,
                        "source": "web",
                    }
                )
        return out
    except Exception:
        return []


def run_search(
    query: str,
    max_results: int = 6,
    tier: str = "balanced",
    depth: str = "balanced",
) -> dict:
    """Search live web + local shared memory and synthesize a grounded, cited answer."""
    q = query.strip()
    if not q:
        return {"query": q, "answer": "", "sources": [], "tier": tier, "depth": depth}

    n = max(1, min(int(max_results), 10))
    depth_key = depth if depth in _DEPTH_INSTRUCTIONS else "balanced"
    depth_guide = _DEPTH_INSTRUCTIONS[depth_key]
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

    if not sources:
        sources.extend(_wikipedia_fallback(q, limit=min(4, n)))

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

    if sources:
        context_lines = []
        for idx, src in enumerate(sources, 1):
            loc = f" ({src['url']})" if src["url"] else ""
            context_lines.append(f"[{idx}] {src['title']}{loc}: {src['snippet']}")
        context = "\n".join(context_lines)
        prompt = (
            "You are NETRA Search Engine. Deliver an accurate, well-structured answer.\n"
            f"{depth_guide}\n"
            "Rules: Cite actual provided sources inline as [1], [2]. Never invent citations. "
            "Distinguish verified facts from assumptions and avoid generic filler.\n\n"
            f"Query: {q}\n\n"
            f"Search Results:\n{context}\n\n"
            "Answer:"
        )
    else:
        prompt = (
            "You are NETRA, an intelligent AI assistant and search engine.\n"
            f"{depth_guide}\n"
            "Live web search returned no external results, so answer directly and accurately "
            "using clean Markdown structure without fabricating citations.\n\n"
            f"Query: {q}\n\n"
            "Answer:"
        )

    answer = ask(prompt, tier=tier)
    if not answer or answer.startswith("LLM error:"):
        if sources:
            answer = "\n\n".join(
                f"[{i}] **{s['title']}**: {s['snippet']}" for i, s in enumerate(sources[:4], 1)
            )
        else:
            answer = (
                "Could not reach live web search or the Gemini API. "
                "Verify your internet connection and `GEMINI_API_KEY` in `.env`."
            )

    return {
        "query": q,
        "answer": answer.strip(),
        "sources": sources,
        "tier": tier,
        "depth": depth_key,
    }
