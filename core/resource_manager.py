"""Module 7: Adaptive Resource Manager optimized for single OpenRouter API key concurrency."""

import asyncio
from contextlib import asynccontextmanager
import threading
import time
from typing import Any


class AdaptiveResourceManager:
    """AIMD concurrency, rate-limit backpressure, latency & cost controller for single-key providers."""

    def __init__(self, min_concurrency: int = 1, max_concurrency: int = 4) -> None:
        self._lock = threading.Lock()
        self._min = max(1, min_concurrency)
        self._max = max(self._min, max_concurrency)
        self._window = min(3, self._max)
        self._in_flight = 0
        self._rate_limited_until = 0.0
        self._stats: dict[str, Any] = {
            "acquired": 0,
            "rate_limits": 0,
            "backpressure_waits": 0,
            "total_cost_usd": 0.0,
        }

    @property
    def current_window(self) -> int:
        with self._lock:
            return self._window

    def record_success(self, latency_ms: float, cost_usd: float = 0.0) -> None:
        with self._lock:
            self._stats["total_cost_usd"] = round(self._stats["total_cost_usd"] + max(0.0, cost_usd), 6)
            if latency_ms < 4000.0 and self._window < self._max:
                self._window += 1

    def record_rate_limit(self, cooldown_s: float = 5.0) -> None:
        with self._lock:
            self._stats["rate_limits"] += 1
            self._window = max(self._min, self._window // 2)
            self._rate_limited_until = max(self._rate_limited_until, time.monotonic() + cooldown_s)

    @asynccontextmanager
    async def acquire(self, timeout_s: float = 30.0):
        deadline = time.monotonic() + timeout_s
        while True:
            now = time.monotonic()
            if now >= deadline:
                raise TimeoutError("AdaptiveResourceManager backpressure timeout")
            with self._lock:
                if now >= self._rate_limited_until and self._in_flight < self._window:
                    self._in_flight += 1
                    self._stats["acquired"] += 1
                    break
                self._stats["backpressure_waits"] += 1
            await asyncio.sleep(0.05)
        try:
            yield
        finally:
            with self._lock:
                self._in_flight = max(0, self._in_flight - 1)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "current_window": self._window,
                "min_concurrency": self._min,
                "max_concurrency": self._max,
                "in_flight": self._in_flight,
                "rate_limit_active": time.monotonic() < self._rate_limited_until,
                **self._stats,
            }


_DEFAULT_RESOURCE_MGR = AdaptiveResourceManager()


def get_resource_manager() -> AdaptiveResourceManager:
    return _DEFAULT_RESOURCE_MGR
