"""Stage 3: Hybrid Retrieval Engine (Dense Vector + Okapi BM25 + RRF + Reranker + Query Cache)."""

from collections import Counter, OrderedDict
import math
import re
import threading
import time
from typing import Any

from rag.schemas import ChunkRecord, KnowledgeNamespace
from rag.vector_store import PersistentRAGStore, get_rag_store

_TOK_RE = re.compile(r"[A-Za-z0-9_.-]{2,}")


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOK_RE.findall(text or "")]


class BM25Retriever:
    """Exact-term & technical-identifier Okapi BM25 retriever."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b

    def search(self, query: str, chunks: list[ChunkRecord], top_k: int = 8) -> list[tuple[ChunkRecord, float]]:
        if not chunks or not (query or "").strip():
            return []
        q_terms = _tokenize(query)
        if not q_terms:
            return []

        docs_tokens = [_tokenize(f"{c.metadata.filename} {c.metadata.section} {c.text}") for c in chunks]
        n_docs = len(docs_tokens)
        avgdl = sum(len(d) for d in docs_tokens) / max(1, n_docs)

        df: Counter[str] = Counter()
        for dt in docs_tokens:
            df.update(set(dt))

        scored: list[tuple[ChunkRecord, float]] = []
        for chunk, dt in zip(chunks, docs_tokens):
            dl = len(dt)
            if dl == 0:
                continue
            tf = Counter(dt)
            score = 0.0
            for term in q_terms:
                if term not in tf:
                    continue
                n_qi = df[term]
                idf = math.log((n_docs - n_qi + 0.5) / (n_qi + 0.5) + 1.0)
                f = tf[term]
                denom = f + self.k1 * (1.0 - self.b + self.b * (dl / max(1.0, avgdl)))
                score += idf * ((f * (self.k1 + 1.0)) / max(1e-9, denom))
            if score > 0:
                scored.append((chunk, round(score, 4)))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


class HybridRetriever:
    """Combines Dense Vector + BM25 via Reciprocal Rank Fusion (RRF), Reranker & Query Cache."""

    def __init__(self, store: PersistentRAGStore | None = None, cache_max: int = 128, ttl_s: float = 120.0) -> None:
        self._store = store or get_rag_store()
        self._bm25 = BM25Retriever()
        self._lock = threading.Lock()
        self._cache: OrderedDict[str, tuple[float, int, list[tuple[ChunkRecord, float]]]] = OrderedDict()
        self._cache_max = cache_max
        self._ttl = ttl_s
        self._stats = {"queries": 0, "cache_hits": 0, "total_ms": 0.0}

    def retrieve(
        self,
        query: str,
        *,
        top_k: int = 5,
        namespaces: list[KnowledgeNamespace] | None = None,
        alpha_dense: float = 0.55,
        alpha_bm25: float = 0.45,
        min_score: float = 0.004,
    ) -> tuple[list[tuple[ChunkRecord, float]], bool]:
        """Run hybrid retrieval + RRF + lightweight reranking. Returns (results, cache_hit)."""
        t0 = time.perf_counter()
        norm_q = (query or "").strip().lower()
        ns_key = ",".join(sorted(namespaces)) if namespaces else "all"
        ckey = f"{ns_key}:{top_k}:{norm_q}"
        now = time.time()

        with self._lock:
            self._stats["queries"] += 1
            cached = self._cache.get(ckey)
            if cached is not None and cached[1] == self._store.version and (now - cached[0]) <= self._ttl:
                self._cache.move_to_end(ckey)
                self._stats["cache_hits"] += 1
                return cached[2], True

        loaded = self._store.load_chunks(namespaces)
        if not loaded:
            return [], False
        chunks = [c for c, _ in loaded]

        cand_k = max(top_k * 3, 12)
        dense_hits = self._store.vector_search(query, top_k=cand_k, namespaces=namespaces)
        bm25_hits = self._bm25.search(query, chunks, top_k=cand_k)

        # Reciprocal Rank Fusion (RRF, k=60)
        rrf_k = 60.0
        scores: dict[str, float] = {}
        by_id: dict[str, ChunkRecord] = {}

        for rank, (c, _) in enumerate(dense_hits, 1):
            by_id[c.chunk_id] = c
            scores[c.chunk_id] = scores.get(c.chunk_id, 0.0) + alpha_dense * (1.0 / (rrf_k + rank))
        for rank, (c, _) in enumerate(bm25_hits, 1):
            by_id[c.chunk_id] = c
            scores[c.chunk_id] = scores.get(c.chunk_id, 0.0) + alpha_bm25 * (1.0 / (rrf_k + rank))

        # Lightweight deterministic reranker: exact phrase & identifier boost
        q_low = norm_q
        q_tokens = set(_tokenize(query))
        reranked: list[tuple[ChunkRecord, float]] = []
        seen_text: set[str] = set()
        for cid, base_s in scores.items():
            c = by_id[cid]
            t_low = c.text.lower()
            sig = t_low[:120]
            if sig in seen_text:
                continue
            seen_text.add(sig)
            boost = 1.0
            if len(q_low) >= 6 and q_low in t_low:
                boost += 0.35
            c_tokens = set(_tokenize(c.text))
            overlap = len(q_tokens & c_tokens) / max(1, len(q_tokens))
            final_s = round(base_s * (boost + overlap * 0.25), 5)
            if final_s >= min_score:
                reranked.append((c, final_s))

        reranked.sort(key=lambda x: x[1], reverse=True)
        out = reranked[:top_k]

        with self._lock:
            self._cache[ckey] = (now, self._store.version, out)
            if len(self._cache) > self._cache_max:
                self._cache.popitem(last=False)
            self._stats["total_ms"] = round(self._stats["total_ms"] + (time.perf_counter() - t0) * 1000.0, 2)
        return out, False

    def stats(self) -> dict[str, Any]:
        with self._lock:
            q = max(1, self._stats["queries"])
            return {
                **self._stats,
                "cache_hit_rate": round(self._stats["cache_hits"] / q, 4) if self._stats["queries"] else 0.0,
                "avg_latency_ms": round(self._stats["total_ms"] / q, 2) if self._stats["queries"] else 0.0,
            }


_DEFAULT_HYBRID_RETRIEVER = HybridRetriever()


def get_hybrid_retriever() -> HybridRetriever:
    return _DEFAULT_HYBRID_RETRIEVER
