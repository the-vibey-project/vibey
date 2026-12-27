# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import threading
import time
from collections import OrderedDict

from vibey.infrastructure.bootstrap.services.interfaces.replay_guard_interface import (
    ReplayGuardInterface,
)


class ReplayGuard(ReplayGuardInterface):
    """Bounded idempotency cache for message deduplication."""

    def __init__(self, *, max_size: int = 10_000, ttl_seconds: float = 3600.0) -> None:
        self._max_size = max_size
        self._ttl = ttl_seconds
        self._seen: OrderedDict[str, float] = OrderedDict()
        self._lock = threading.Lock()

    def seen(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            self._evict(now)
            if key in self._seen:
                return True
            self._seen[key] = now
            if len(self._seen) > self._max_size:
                self._seen.popitem(last=False)
            return False

    def _evict(self, now: float) -> None:
        expired = [k for k, ts in self._seen.items() if now - ts > self._ttl]
        for k in expired:
            del self._seen[k]
