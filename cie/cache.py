"""Context Cache Manager: thread-safe LRU + TTL + version-aware invalidation."""

from collections import OrderedDict
import hashlib
import threading
import time
from cie.schemas import ContextPackage


class ContextCacheManager:
    """Caches ContextPackages keyed by (agent_id, task_hash, handoff_sig) with version invalidation."""

    def __init__(self, max_entries: int = 128, ttl_seconds: float = 180.0) -> None:
        self._lock = threading.Lock()
        self._max = max_entries
        self._ttl = ttl_seconds
        self._store: OrderedDict[str, tuple[float, int, ContextPackage]] = OrderedDict()

    @staticmethod
    def make_key(agent_id: str, task: str, handoff_sig: str = "") -> str:
        digest = hashlib.sha256(f"{agent_id}:{task}:{handoff_sig}".encode("utf-8", errors="ignore")).hexdigest()[:20]
        return f"{agent_id}:{digest}"

    def get(self, key: str, current_version: int) -> ContextPackage | None:
        now = time.time()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            ts, ver, pkg = entry
            if ver != current_version or (now - ts) > self._ttl:
                self._store.pop(key, None)
                return None
            self._store.move_to_end(key)
            return pkg.model_copy(update={"cache_hit": True})

    def put(self, key: str, version: int, pkg: ContextPackage) -> None:
        with self._lock:
            self._store[key] = (time.time(), version, pkg.model_copy(update={"cache_hit": False}))
            self._store.move_to_end(key)
            while len(self._store) > self._max:
                self._store.popitem(last=False)

    def invalidate_all(self) -> None:
        with self._lock:
            self._store.clear()


_DEFAULT_CACHE = ContextCacheManager()


def get_context_cache() -> ContextCacheManager:
    """Return the process-wide CIE ContextCacheManager."""
    return _DEFAULT_CACHE
