"""Modular Embedding Service with batching, SHA-256 caching, and version tracking."""

from collections import OrderedDict
import hashlib
import threading
import time
from typing import Any
import numpy as np

from core.config import get_settings


class EmbeddingService:
    """Thread-safe embedding service using cached SentenceTransformer + deterministic fallback."""

    def __init__(self, model_name: str | None = None, cache_max: int = 2048) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self.version = f"st:{self.model_name}"
        self._lock = threading.Lock()
        self._model = None
        self._cache: OrderedDict[str, list[float]] = OrderedDict()
        self._cache_max = cache_max
        self._stats = {"hits": 0, "misses": 0, "batches": 0, "embed_ms": 0.0}

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    self._model = SentenceTransformer(self.model_name)
        return self._model

    @staticmethod
    def _text_hash(text: str) -> str:
        return hashlib.sha256((text or "").encode("utf-8", errors="ignore")).hexdigest()[:24]

    @staticmethod
    def _hash_fallback(text: str, dim: int = 384) -> list[float]:
        """Deterministic normalized hashing projection if SentenceTransformer cannot load."""
        vec = np.zeros(dim, dtype=np.float32)
        for tok in (text or "").lower().split():
            h = int(hashlib.md5(tok.encode("utf-8", errors="ignore")).hexdigest(), 16)
            vec[h % dim] += 1.0
        norm = float(np.linalg.norm(vec)) + 1e-9
        return (vec / norm).tolist()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Batch-embed texts with SHA-256 cache reuse for unchanged content."""
        if not texts:
            return []
        t0 = time.perf_counter()
        results: list[list[float] | None] = [None] * len(texts)
        missing_idx: list[int] = []
        missing_txt: list[str] = []
        missing_hashes: list[str] = []

        with self._lock:
            for i, txt in enumerate(texts):
                key = f"{self.version}:{self._text_hash(txt)}"
                cached = self._cache.get(key)
                if cached is not None:
                    self._cache.move_to_end(key)
                    self._stats["hits"] += 1
                    results[i] = cached
                else:
                    self._stats["misses"] += 1
                    missing_idx.append(i)
                    missing_txt.append(txt)
                    missing_hashes.append(key)

        if missing_txt:
            try:
                model = self._get_model()
                vecs = model.encode(missing_txt, normalize_embeddings=True, batch_size=32)
                encoded = [v.tolist() if hasattr(v, "tolist") else list(v) for v in vecs]
            except Exception:
                encoded = [self._hash_fallback(t) for t in missing_txt]

            with self._lock:
                self._stats["batches"] += 1
                for idx, key, vec in zip(missing_idx, missing_hashes, encoded):
                    results[idx] = vec
                    self._cache[key] = vec
                    if len(self._cache) > self._cache_max:
                        self._cache.popitem(last=False)

        with self._lock:
            self._stats["embed_ms"] = round(self._stats["embed_ms"] + (time.perf_counter() - t0) * 1000.0, 2)
        return [r or [] for r in results]

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = self._stats["hits"] + self._stats["misses"]
            return {
                "model": self.model_name,
                "version": self.version,
                **self._stats,
                "cache_hit_rate": round(self._stats["hits"] / total, 4) if total else 0.0,
            }


_DEFAULT_EMBEDDINGS = EmbeddingService()


def get_embedding_service() -> EmbeddingService:
    return _DEFAULT_EMBEDDINGS
