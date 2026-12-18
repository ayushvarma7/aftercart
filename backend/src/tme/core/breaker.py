"""A small circuit breaker: after repeated failures a component is skipped for a cool-down."""

from __future__ import annotations

import threading
import time


class CircuitBreaker:
    def __init__(self, threshold: int = 5, cooldown_s: float = 10.0) -> None:
        self.threshold = threshold
        self.cooldown_s = cooldown_s
        self._mu = threading.Lock()
        self._fails = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> str:
        with self._mu:
            if self._opened_at is None:
                return "closed"
            return "half_open" if time.monotonic() - self._opened_at >= self.cooldown_s else "open"

    def allow(self) -> bool:
        """Closed: yes. Open: no. Half-open: yes (one probe at a time is not enforced)."""
        return self.state != "open"

    def success(self) -> None:
        with self._mu:
            self._fails = 0
            self._opened_at = None

    def failure(self) -> None:
        with self._mu:
            self._fails += 1
            if self._fails >= self.threshold:
                self._opened_at = time.monotonic()
