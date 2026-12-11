"""Reliability Engine: circuit breakers, jittered exponential backoff, and deadline-aware retries."""

import asyncio
import random
import threading
import time
from typing import Awaitable, Callable, Literal, TypeVar

T = TypeVar("T")

CircuitState = Literal["CLOSED", "OPEN", "HALF_OPEN"]

_PERMANENT_MARKERS = (
    "400",
    "401",
    "403",
    "404",
    "invalid_api_key",
    "invalid api key",
    "unauthorized",
    "forbidden",
    "malformed",
    "validation",
)


def is_permanent_error(err: Exception) -> bool:
    """Return True for non-retryable auth/client errors."""
    msg = str(err).lower()
    return any(m in msg for m in _PERMANENT_MARKERS)


def compute_backoff_delay(attempt: int, base_s: float = 0.35, max_s: float = 6.0) -> float:
    """Exponential backoff with randomized full jitter."""
    exp = min(max_s, base_s * (2 ** max(0, attempt)))
    return round(exp * (0.6 + random.uniform(0.0, 0.4)), 4)


class CircuitBreaker:
    """Thread-safe circuit breaker protecting external model/provider calls."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        recovery_timeout_s: float = 20.0,
    ) -> None:
        self.name = name
        self.failure_threshold = max(1, failure_threshold)
        self.recovery_timeout_s = max(1.0, recovery_timeout_s)
        self._lock = threading.Lock()
        self._state: CircuitState = "CLOSED"
        self._failures = 0
        self._opened_at = 0.0

    @property
    def state(self) -> CircuitState:
        with self._lock:
            if self._state == "OPEN" and (time.monotonic() - self._opened_at) >= self.recovery_timeout_s:
                self._state = "HALF_OPEN"
            return self._state

    def allow_request(self) -> bool:
        return self.state in ("CLOSED", "HALF_OPEN")

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._state = "CLOSED"

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold or self._state == "HALF_OPEN":
                self._state = "OPEN"
                self._opened_at = time.monotonic()

    def status(self) -> dict:
        return {
            "name": self.name,
            "state": self.state,
            "failures": self._failures,
            "failure_threshold": self.failure_threshold,
        }


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    *,
    deadline_monotonic: float | None = None,
    max_attempts: int = 2,
    breaker: CircuitBreaker | None = None,
    on_retry: Callable[[], None] | None = None,
) -> T:
    """Execute async fn with circuit breaker, jittered backoff, and remaining-deadline checks."""
    if breaker is not None and not breaker.allow_request():
        raise RuntimeError(f"Circuit breaker OPEN for {breaker.name}")

    last_err: Exception | None = None
    for attempt in range(max(1, max_attempts)):
        if deadline_monotonic is not None and time.monotonic() >= deadline_monotonic:
            raise TimeoutError("Execution deadline exceeded before attempt")
        try:
            res = await fn()
            if breaker is not None:
                breaker.record_success()
            return res
        except Exception as exc:
            last_err = exc
            if is_permanent_error(exc):
                raise
            if breaker is not None:
                breaker.record_failure()
            if attempt + 1 >= max_attempts:
                break
            delay = compute_backoff_delay(attempt)
            if deadline_monotonic is not None:
                rem = deadline_monotonic - time.monotonic()
                if rem <= delay:
                    break
            if on_retry is not None:
                on_retry()
            await asyncio.sleep(delay)
    raise RuntimeError(f"Operation failed after retries: {last_err}")
