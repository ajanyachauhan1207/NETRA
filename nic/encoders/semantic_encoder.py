"""Phase 3 Semantic Understanding Encoder: MiniLM embeddings + structured feature fusion."""

from collections import OrderedDict
import threading
import time
from typing import Any

import numpy as np

from nic.config import get_nic_config
from nic.feedback.dataset_builder import extract_structured_features

FEATURE_KEYS: tuple[str, ...] = (
    "char_len",
    "word_count",
    "question_mark",
    "multi_clause",
    "has_code_ext",
    "has_data_ext",
    "has_image_ext",
    "has_ml_kw",
    "has_deploy_kw",
    "has_security_kw",
    "has_search_kw",
)

_FEATURE_SCALES: dict[str, float] = {
    "char_len": 200.0,
    "word_count": 35.0,
    "question_mark": 1.0,
    "multi_clause": 4.0,
    "has_code_ext": 1.0,
    "has_data_ext": 1.0,
    "has_image_ext": 1.0,
    "has_ml_kw": 1.0,
    "has_deploy_kw": 1.0,
    "has_security_kw": 1.0,
    "has_search_kw": 1.0,
}


class SemanticEncoder:
    """Compact pretrained text encoder (MiniLM) with LRU cache and structured feature fusion."""

    def __init__(self, model_name: str | None = None, device: str | None = None, cache_size: int = 512) -> None:
        cfg = get_nic_config()
        self.model_name = model_name or cfg.encoder_name
        self.device = device or cfg.device
        self.cache_size = max(16, cache_size)
        self._lock = threading.Lock()
        self._model = None
        self._hashing = None
        self._backend: str | None = None
        self._dim: int = 384
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()

    @property
    def backend(self) -> str:
        self._ensure_loaded()
        return self._backend or "unknown"

    @property
    def embedding_dim(self) -> int:
        self._ensure_loaded()
        return self._dim

    @property
    def fused_dim(self) -> int:
        return self.embedding_dim + len(FEATURE_KEYS)

    def _ensure_loaded(self) -> None:
        if self._backend is not None:
            return
        with self._lock:
            if self._backend is not None:
                return
            try:
                from sentence_transformers import SentenceTransformer

                try:
                    self._model = SentenceTransformer(
                        self.model_name, device=self.device, local_files_only=True
                    )
                except Exception:
                    self._model = SentenceTransformer(self.model_name, device=self.device)
                get_dim = getattr(
                    self._model,
                    "get_embedding_dimension",
                    getattr(self._model, "get_sentence_embedding_dimension", None),
                )
                dim = get_dim() if callable(get_dim) else 384
                self._dim = int(dim or 384)
                self._backend = "sentence_transformer"
                return
            except Exception:
                from sklearn.feature_extraction.text import HashingVectorizer

                self._hashing = HashingVectorizer(
                    n_features=384,
                    ngram_range=(1, 2),
                    alternate_sign=False,
                    norm="l2",
                )
                self._dim = 384
                self._backend = "hashing_fallback"

    def encode_text(self, texts: list[str]) -> tuple[np.ndarray, dict[str, Any]]:
        """Encode texts into L2-normalized dense vectors with LRU caching."""
        self._ensure_loaded()
        t0 = time.perf_counter()
        results: list[np.ndarray | None] = [None] * len(texts)
        missing_idx: list[int] = []
        missing_texts: list[str] = []
        hits = 0

        with self._lock:
            for i, txt in enumerate(texts):
                key = (txt or "").strip()
                cached = self._cache.get(key)
                if cached is not None:
                    self._cache.move_to_end(key)
                    results[i] = cached
                    hits += 1
                else:
                    missing_idx.append(i)
                    missing_texts.append(key)

        if missing_texts:
            if self._backend == "sentence_transformer" and self._model is not None:
                vecs = self._model.encode(
                    missing_texts,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                arr = np.asarray(vecs, dtype=np.float32)
            else:
                assert self._hashing is not None
                arr = self._hashing.transform(missing_texts).toarray().astype(np.float32)

            with self._lock:
                for j, orig_i in enumerate(missing_idx):
                    v = arr[j]
                    results[orig_i] = v
                    k = missing_texts[j]
                    self._cache[k] = v
                    if len(self._cache) > self.cache_size:
                        self._cache.popitem(last=False)

        mat = np.vstack([r for r in results if r is not None]) if results else np.zeros((0, self._dim), dtype=np.float32)
        ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return mat, {"backend": self._backend, "cache_hits": hits, "cache_misses": len(missing_texts), "encode_ms": ms}

    @staticmethod
    def encode_structured(texts: list[str]) -> np.ndarray:
        """Convert structured features into scaled float32 vectors."""
        rows = []
        for t in texts:
            feats = extract_structured_features(t)
            rows.append([min(2.0, float(feats[k]) / _FEATURE_SCALES[k]) for k in FEATURE_KEYS])
        return np.asarray(rows, dtype=np.float32) if rows else np.zeros((0, len(FEATURE_KEYS)), dtype=np.float32)

    def encode_fused(self, texts: list[str]) -> tuple[np.ndarray, dict[str, Any]]:
        """Fuse semantic embeddings with scaled structured features."""
        emb, meta = self.encode_text(texts)
        struct = self.encode_structured(texts)
        fused = np.hstack([emb, struct]).astype(np.float32)
        return fused, meta


_DEFAULT_ENCODER: SemanticEncoder | None = None


def get_semantic_encoder() -> SemanticEncoder:
    global _DEFAULT_ENCODER
    if _DEFAULT_ENCODER is None:
        _DEFAULT_ENCODER = SemanticEncoder()
    return _DEFAULT_ENCODER
