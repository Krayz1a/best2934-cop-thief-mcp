"""Centralized API Gatekeeper (assignment §5).

Every outbound external API call (Claude, Ollama) must go through this manager.
It enforces a per-minute rate limit *before* each call, caps concurrency,
queues callers when the limit is hit (FIFO, with bounded depth + backpressure),
retries transient failures, and logs every call. All limits come from
``config/rate_limits.json`` — never hard-coded (§5.2).

The clock and sleep functions are injectable so the behaviour is deterministic
and fast to unit-test.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any

_WINDOW_SECONDS = 60.0


class QueueFullError(RuntimeError):
    """Raised when the request queue is at capacity (backpressure)."""


class ApiGatekeeper:
    def __init__(self, limits: dict[str, Any], *,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.rpm = int(limits.get("requests_per_minute", 30))
        self.concurrent_max = int(limits.get("concurrent_max", 5))
        self.max_retries = int(limits.get("max_retries", 3))
        self.retry_after = float(limits.get("retry_after_seconds", 30))
        self.queue_max = int(limits.get("queue_max_depth", 100))
        self._clock = clock
        self._sleep = sleep
        self._calls: deque[float] = deque()      # timestamps in the last window
        self._lock = threading.Lock()
        self._sem = threading.BoundedSemaphore(self.concurrent_max)
        self._waiting = 0
        self._log: list[dict[str, Any]] = []

    @classmethod
    def from_config(cls, rate_limits: dict[str, Any], service: str = "default",
                    **kw) -> ApiGatekeeper:
        services = rate_limits.get("services", {})
        limits = services.get(service, services.get("default", {}))
        return cls(limits, **kw)

    def get_queue_status(self) -> dict[str, int]:
        with self._lock:
            return {"waiting": self._waiting, "queue_max": self.queue_max,
                    "recent_calls": len(self._calls)}

    def execute(self, api_call: Callable[..., Any], *args, **kwargs) -> Any:
        """Run ``api_call`` through the gatekeeper. Raises ``QueueFullError`` if
        the queue is saturated; retries transient failures up to ``max_retries``."""
        with self._lock:
            if self._waiting >= self.queue_max:
                raise QueueFullError("request queue is full (backpressure)")
            self._waiting += 1
        try:
            with self._sem:                      # cap concurrency
                self._throttle()                 # enforce rate before the call
                return self._call_with_retries(api_call, *args, **kwargs)
        finally:
            with self._lock:
                self._waiting -= 1

    def _throttle(self) -> None:
        """Block (FIFO) until a request slot is free in the rolling window."""
        while True:
            with self._lock:
                now = self._clock()
                while self._calls and now - self._calls[0] >= _WINDOW_SECONDS:
                    self._calls.popleft()
                if len(self._calls) < self.rpm:
                    self._calls.append(now)
                    return
                wait = _WINDOW_SECONDS - (now - self._calls[0])
            self._sleep(max(wait, 0.0))

    def _call_with_retries(self, api_call: Callable[..., Any], *args, **kwargs) -> Any:
        last: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                result = api_call(*args, **kwargs)
                self._log.append({"ok": True, "attempt": attempt})
                return result
            except Exception as exc:  # noqa: BLE001 - retry transient failures
                last = exc
                self._log.append({"ok": False, "attempt": attempt, "error": str(exc)})
                if attempt < self.max_retries:
                    self._sleep(self.retry_after)
        raise last  # type: ignore[misc]
