"""AI Search Engine with adaptive search modes, parallel retrieval, caching, and SSE streaming."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import re
import threading
import time
from urllib.parse import urlparse

import httpx
from ddgs import DDGS

from core.llm import ask, generate_stream
from core.memory import search as memory_search
from core.router_outcomes import record_outcome
from core.telemetry import record_cache, record_latency

_DEPTH_INSTRUCTIONS = {
    "concise": (
        "Response depth: CONCISE. Give a very simple, direct answer in 1-3 short sentences. "
        "Plain language, zero filler."
    ),
    "balanced": (
        "Response depth: BALANCED. Give a simple, clear, easy-to-read answer in plain language. "
        "Use short sentences or a few brief bullets. Avoid long walls of text or jargon."
    ),
    "detailed": (
        "Response depth: DETAILED. Provide a comprehensive, structured report with an Executive Summary, "
        "key findings, supporting evidence/comparisons, and a clear conclusion."
    ),
}

_SEARCH_CACHE_LOCK = threading.Lock()
_SEARCH_CACHE: OrderedDict[tuple, tuple[float, list[dict]]] = OrderedDict()
_SEARCH_CACHE_TTL = 300.0
_SEARCH_CACHE_MAX = 64

_NO_SEARCH_GREETINGS = {
    "hi", "hello", "hey", "yo", "sup", "thanks", "thank you", "ok", "okay", "bye",
    "good morning", "good evening", "good afternoon", "who are you", "help",
}
_LOCAL_TASK_PREFIXES = (
    "write ", "code ", "implement ", "refactor ", "debug ", "fix ", "convert ",
    "translate ", "calculate ", "solve ", "simplify ", "summarize this", "explain this code",
)


def resolve_search_mode(query: str, mode: str = "auto", depth: str = "balanced") -> str:
    """Resolve effective search mode: 'none', 'targeted', or 'deep'."""
    m = (mode or "auto").strip().lower()
    if m in ("none", "targeted", "deep"):
        return m
    q = (query or "").strip().lower()
    if not q:
        return "none"
    if q in _NO_SEARCH_GREETINGS or (len(q.split()) <= 2 and q.rstrip("?!.") in _NO_SEARCH_GREETINGS):
        return "none"
    if any(q.startswith(p) for p in _LOCAL_TASK_PREFIXES) and "latest" not in q and "202" not in q:
        return "none"
    if depth == "detailed":
        return "deep"
    try:
        from nic.config import get_nic_config
        from nic.serving import recommend as nic_recommend

        cfg = get_nic_config()
        nic_rec = nic_recommend(q, depth=depth)
        is_ood = bool(nic_rec.uncertainty.get("is_ood", False))
        if nic_rec.confidence_band == "high" and not is_ood:
            if nic_rec.deployment_mode == "assisted":
                return nic_rec.search_strategy
            if nic_rec.deployment_mode == "active" and "search_strategy" in cfg.active_allowed_decisions:
                return nic_rec.search_strategy
    except Exception:
        pass
    try:
        from core.neural_router import predict_execution_strategy

        strat = predict_execution_strategy(q)
        if not strat.get("needs_search", True) and strat.get("complexity") == "low":
            return "none"
        if strat.get("complexity") == "high" and strat.get("needs_search"):
            return "deep"
    except Exception:
        pass
    return "targeted"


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


def _norm_url(url: str) -> str:
    if not url:
        return ""
    try:
        p = urlparse(url.strip().lower())
        return f"{p.netloc}{p.path.rstrip('/')}"
    except Exception:
        return url.strip().lower()


def _dedupe_and_rank(query: str, sources: list[dict], limit: int) -> list[dict]:
    """Deduplicate by URL/title and rank by query-term relevance."""
    q_terms = {w for w in re.findall(r"\w+", query.lower()) if len(w) > 2}
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    scored: list[tuple[float, dict]] = []

    for idx, src in enumerate(sources):
        title = str(src.get("title") or "").strip()
        url = str(src.get("url") or "").strip()
        snippet = str(src.get("snippet") or "").strip()
        u_key = _norm_url(url)
        t_key = re.sub(r"\W+", " ", title.lower()).strip()
        if u_key and u_key in seen_urls:
            continue
        if t_key and t_key in seen_titles:
            continue
        if u_key:
            seen_urls.add(u_key)
        if t_key:
            seen_titles.add(t_key)

        hay = f"{title} {snippet}".lower()
        hits = sum(1 for t in q_terms if t in hay) if q_terms else 0
        overlap = hits / max(1, len(q_terms))
        source_bonus = 0.15 if src.get("source") == "web" else 0.05
        order_bonus = max(0.0, 0.2 - idx * 0.02)
        score = overlap + source_bonus + order_bonus
        scored.append((score, src))

    scored.sort(key=lambda x: -x[0])
    return [item for _, item in scored[:limit]]


def _gather_sources(query: str, max_results: int, effective_mode: str = "targeted") -> list[dict]:
    """Gather sources according to mode ('none', 'targeted', 'deep') with caching."""
    if effective_mode == "none":
        return []

    t0 = time.perf_counter()
    n = max(1, min(int(max_results), 8))
    cache_key = (query.strip().lower(), effective_mode, n)
    now = time.time()
    with _SEARCH_CACHE_LOCK:
        hit = _SEARCH_CACHE.get(cache_key)
        if hit is not None and (now - hit[0]) <= _SEARCH_CACHE_TTL:
            _SEARCH_CACHE.move_to_end(cache_key)
            record_cache("search", True)
            record_latency("search_ms", (time.perf_counter() - t0) * 1000.0)
            return [dict(item) for item in hit[1]]

    record_cache("search", False)
    web_sources: list[dict] = []
    wiki_sources: list[dict] = []
    mem_sources: list[dict] = []

    workers = 3 if effective_mode == "deep" else 2
    with ThreadPoolExecutor(max_workers=workers) as pool:
        f_web = pool.submit(_ddgs_search, query, n)
        f_mem = pool.submit(memory_search, query, 2)
        f_wiki = pool.submit(_wikipedia_fallback, query, min(3, n)) if effective_mode == "deep" else None
        try:
            web_sources = f_web.result(timeout=4.0)
        except Exception:
            web_sources = []
        if f_wiki is not None:
            try:
                wiki_sources = f_wiki.result(timeout=3.5)
            except Exception:
                wiki_sources = []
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

    if effective_mode == "targeted" and not web_sources:
        wiki_sources = _wikipedia_fallback(query, limit=min(3, n))

    combined = _dedupe_and_rank(query, [*web_sources, *wiki_sources, *mem_sources], limit=n + 2)
    with _SEARCH_CACHE_LOCK:
        _SEARCH_CACHE[cache_key] = (time.time(), [dict(item) for item in combined])
        if len(_SEARCH_CACHE) > _SEARCH_CACHE_MAX:
            _SEARCH_CACHE.popitem(last=False)

    record_latency("search_ms", (time.perf_counter() - t0) * 1000.0)
    return combined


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


def _resolve_search_with_nic(
    query: str, mode: str = "auto", depth: str = "balanced", tier: str = "balanced"
) -> tuple[str, dict]:
    """Resolve effective search mode and return any NIC shadow recommendation metadata."""
    nic_meta: dict = {}
    q = (query or "").strip().lower()
    if q:
        try:
            from nic.config import get_nic_config
            from nic.serving import recommend as nic_recommend

            cfg = get_nic_config()
            nic_rec = nic_recommend(q, depth=depth, explicit_tier=tier if tier in ("fast", "balanced", "pro") else None)
            is_ood = bool(nic_rec.uncertainty.get("is_ood", False))
            nic_meta = {
                "request_id": nic_rec.request_id,
                "category": nic_rec.intent,
                "predicted_agent": nic_rec.agents[0] if nic_rec.agents else None,
                "predicted_model_tier": nic_rec.model_tier,
                "predicted_search_strategy": nic_rec.search_strategy,
                "confidence": nic_rec.confidence,
                "confidence_band": nic_rec.confidence_band,
                "is_ood": is_ood,
                "predicted_latency_ms": nic_rec.predicted_latency_ms,
                "predicted_tokens": nic_rec.predicted_tokens,
                "fallback_status": nic_rec.fallback_recommendation,
            }
            m = (mode or "auto").strip().lower()
            if m in ("none", "targeted", "deep"):
                return m, nic_meta
            if q in _NO_SEARCH_GREETINGS or (len(q.split()) <= 2 and q.rstrip("?!.") in _NO_SEARCH_GREETINGS):
                return "none", nic_meta
            if any(q.startswith(p) for p in _LOCAL_TASK_PREFIXES) and "latest" not in q and "202" not in q:
                return "none", nic_meta
            if depth == "detailed":
                return "deep", nic_meta
            if nic_rec.confidence_band == "high" and not is_ood:
                if nic_rec.deployment_mode == "assisted":
                    return nic_rec.search_strategy, nic_meta
                if nic_rec.deployment_mode == "active" and "search_strategy" in cfg.active_allowed_decisions:
                    return nic_rec.search_strategy, nic_meta
        except Exception:
            pass
    return resolve_search_mode(query, mode=mode, depth=depth), nic_meta


def run_search(
    query: str,
    max_results: int = 5,
    tier: str = "balanced",
    depth: str = "balanced",
    mode: str = "auto",
) -> dict:
    """Search live web + local shared memory and synthesize a grounded, cited answer."""
    q = query.strip()
    if not q:
        return {"query": q, "answer": "", "sources": [], "tier": tier, "depth": depth, "mode": "none"}

    t0 = time.perf_counter()
    effective_mode, nic_meta = _resolve_search_with_nic(q, mode=mode, depth=depth, tier=tier)
    sources = _gather_sources(q, max_results, effective_mode=effective_mode)
    prompt = _build_prompt(q, sources, depth)
    answer = ask(prompt, tier=tier)

    status = "completed"
    if not answer or answer.startswith("LLM error:"):
        status = "fallback"
        if sources:
            answer = "\n\n".join(
                f"[{i}] **{s['title']}**: {s['snippet']}" for i, s in enumerate(sources[:4], 1)
            )
        else:
            answer = (
                "Could not reach live web search or the Gemini API. "
                "Verify your internet connection and `GEMINI_API_KEY` in `.env`."
            )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    record_outcome(
        task=q,
        category=str(nic_meta.pop("category", "web_research")),
        selected_model=tier,
        selected_agent="search_engine",
        strategy=f"search:{effective_mode}",
        actual_search_strategy=effective_mode,
        total_latency_ms=elapsed_ms,
        tokens=None,
        status=status,
        confidence=float(nic_meta.pop("confidence", 0.0)),
        **nic_meta,
    )

    return {
        "query": q,
        "answer": answer.strip(),
        "sources": sources,
        "tier": tier,
        "depth": depth,
        "mode": effective_mode,
    }


def stream_search(
    query: str,
    max_results: int = 5,
    tier: str = "balanced",
    depth: str = "balanced",
    mode: str = "auto",
):
    """Generator yielding ('sources', list) then ('chunk', str) events for low-latency SSE."""
    q = query.strip()
    if not q:
        yield "sources", []
        yield "done", ""
        return

    t0 = time.perf_counter()
    effective_mode, nic_meta = _resolve_search_with_nic(q, mode=mode, depth=depth, tier=tier)
    sources = _gather_sources(q, max_results, effective_mode=effective_mode)
    yield "sources", sources

    prompt = _build_prompt(q, sources, depth)
    status = "completed"
    try:
        for delta in generate_stream(prompt, tier=tier):
            yield "chunk", delta
    except Exception:
        status = "fallback"
        fallback = (
            "\n\n".join(f"[{i}] **{s['title']}**: {s['snippet']}" for i, s in enumerate(sources[:4], 1))
            if sources
            else "Could not reach Gemini streaming API."
        )
        yield "chunk", fallback
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    record_outcome(
        task=q,
        category=str(nic_meta.pop("category", "web_research")),
        selected_model=tier,
        selected_agent="search_engine",
        strategy=f"search:{effective_mode}",
        actual_search_strategy=effective_mode,
        total_latency_ms=elapsed_ms,
        tokens=None,
        status=status,
        confidence=float(nic_meta.pop("confidence", 0.0)),
        **nic_meta,
    )
    yield "done", ""
