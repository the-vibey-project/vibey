# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.token_bucket_interface import (
    TokenBucketInterface,
)


class TokenBucket(TokenBucketInterface):
    def __init__(
        self,
        *,
        budget: float,
        refill_per_second: float,
        name: str = "default",
        counter_namespace: str = "ratelimit",
        clock: Callable[[], float] | None = None,
    ) -> None:
        if budget < 0 or refill_per_second < 0:
            raise ValueError("budget and refill_per_second must be non-negative")
        self._budget = float(budget)
        self._refill = float(refill_per_second)
        self._tokens = float(budget)
        self._name = name
        self._namespace = counter_namespace
        self._clock = clock if clock is not None else time.monotonic
        self._last = self._clock()
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        return self._name

    @property
    def budget(self) -> float:
        return self._budget

    def consume(self, n: float = 1.0) -> bool:
        with self._lock:
            now = self._clock()
            elapsed = now - self._last
            self._tokens = min(self._budget, self._tokens + elapsed * self._refill)
            self._last = now
            if self._tokens >= n:
                self._tokens -= n
                Counters.bump_counter(f"{self._namespace}.{self._name}.allowed")
                return True
            Counters.bump_counter(f"{self._namespace}.{self._name}.rejected")
            return False

    def wait_seconds(self, n: float = 1.0) -> float:
        """Seconds until `n` tokens are there to consume: 0.0 now, infinity if never."""
        with self._lock:
            refilled = (self._clock() - self._last) * self._refill
            tokens = min(self._budget, self._tokens + refilled)
            if tokens >= n:
                return 0.0
            if self._refill == 0 or n > self._budget:
                return math.inf
            return (n - tokens) / self._refill

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "name": self._name,
                "tokens": round(self._tokens, 3),
                "budget": self._budget,
                "refill_per_second": self._refill,
                "last_refill_age_seconds": round(self._clock() - self._last, 3),
            }
