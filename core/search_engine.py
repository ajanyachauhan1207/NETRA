"""AI Search Engine combining fast parallel retrieval and streaming Gemini synthesis."""

from concurrent.futures import ThreadPoolExecutor
import re

import httpx
from ddgs import DDGS

from core.llm import ask, generate_stream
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


def _ddgs_search(query: str, limit: int) -> list[dict]:
    try:
        rows = list(DDGS(timeout=3.5).text(query, max_results=limit))
        return [
            {
                "title": str(r.get("title") or "Web result"),
                "url": str(r.get("href") or ""),
                "snippet": str(r.get("body") or "")[:240],
                "source": "web",
            }
            for r in rows
        ]
    except Exception:
        return []


def _wikipedia_fallback(query: str, limit: int = 3) -> list[dict]:
    """Fast Wikipedia Search API fallback."""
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
            timeout=3.5,
        )
        r.raise_for_status()
        items = r.json().get("query", {}).get("search", [])
        out = []
        for item in items:
            title = str(item.get("title") or "")
            snippet = re.sub(r"<[^>]+>", "", str(item.get("snippet") or "")).strip()[:240]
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


def _gather_sources(query: str, max_results: int) -> list[dict]:
    """Run web search and local memory lookup in parallel with tight timeouts."""
    n = max(1, min(int(max_results), 8))
    web_sources: list[dict] = []
    mem_sources: list[dict] = []

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_web = pool.submit(_ddgs_search, query, n)
        f_mem = pool.submit(memory_search, query, 2)
        try:
            web_sources = f_web.result(timeout=4.0)
        except Exception:
            web_sources = []
        try:
            mem_hits = f_mem.result(timeout=1.5)
            mem_sources = [
                {
                    "title": f"Memory ({h.get('kind', 'chunk')})",
                    "url": "",
                    "snippet": str(h.get("text") or "")[:240],
                    "source": "memory",
                }
                for h in mem_hits
            ]
        except Exception:
            mem_sources = []

    if not web_sources:
        web_sources = _wikipedia_fallback(query, limit=min(3, n))

    return [*web_sources, *mem_sources]


def _build_prompt(query: str, sources: list[dict], depth: str) -> str:
    depth_key = depth if depth in _DEPTH_INSTRUCTIONS else "balanced"
    depth_guide = _DEPTH_INSTRUCTIONS[depth_key]

    if sources:
        context_lines = [
            f"[{idx}] {src['title']}: {src['snippet']}"
            for idx, src in enumerate(sources[:6], 1)
        ]
        context = "\n".join(context_lines)
        return (
            "You are NETRA Search Engine. Deliver an accurate, well-structured answer.\n"
            f"{depth_guide}\n"
            "Cite actual provided sources inline as [1], [2]. Never invent citations or filler.\n\n"
            f"Query: {query}\n\n"
            f"Search Results:\n{context}\n\n"
            "Answer:"
        )

    return (
        "You are NETRA, an intelligent AI assistant and search engine.\n"
        f"{depth_guide}\n"
        "Answer directly and concisely using clean Markdown without fabricating citations.\n\n"
        f"Query: {query}\n\n"
        "Answer:"
    )


def run_search(
    query: str,
    max_results: int = 5,
    tier: str = "balanced",
    depth: str = "balanced",
) -> dict:
    """Search live web + local shared memory and synthesize a grounded, cited answer."""
    q = query.strip()
    if not q:
        return {"query": q, "answer": "", "sources": [], "tier": tier, "depth": depth}

    sources = _gather_sources(q, max_results)
    prompt = _build_prompt(q, sources, depth)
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
        "depth": depth,
    }


def stream_search(
    query: str,
    max_results: int = 5,
    tier: str = "balanced",
    depth: str = "balanced",
):
    """Generator yielding ('sources', list) then ('chunk', str) events for low-latency SSE."""
    q = query.strip()
    if not q:
        yield "sources", []
        yield "done", ""
        return

    sources = _gather_sources(q, max_results)
    yield "sources", sources

    prompt = _build_prompt(q, sources, depth)
    try:
        for delta in generate_stream(prompt, tier=tier):
            yield "chunk", delta
    except Exception:
        fallback = (
            "\n\n".join(f"[{i}] **{s['title']}**: {s['snippet']}" for i, s in enumerate(sources[:4], 1))
            if sources
            else "Could not reach Gemini streaming API."
        )
        yield "chunk", fallback
    yield "done", ""
