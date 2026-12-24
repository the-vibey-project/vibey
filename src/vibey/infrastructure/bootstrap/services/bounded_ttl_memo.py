# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A bounded least-recently-used memo with per-entry expiry (sub-doctrine 10.e).

The family had no general bounded memo with expiry: `identity.TokenCache` is
token-specific module state. The surface cache lane reads through this one, with
an expiry that never outlives the server's own.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable, Hashable

from vibey.infrastructure.bootstrap.models.memo_stats import MemoStats
from vibey.infrastructure.bootstrap.services.interfaces.bounded_ttl_memo_interface import (
    BoundedTtlMemoInterface,
)


class BoundedTtlMemo[K: Hashable, V](BoundedTtlMemoInterface[K, V]):
    """Not thread-safe: one event loop owns it."""

    def __init__(self, max_entries: int, *, clock: Callable[[], float] = time.monotonic) -> None:
        if max_entries < 0:
            raise ValueError("max_entries must be >= 0")
        self._max_entries = max_entries
        self._clock = clock
        # Each value with the clock reading it expires at, least recently used first.
        self._entries: OrderedDict[K, tuple[V, float | None]] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def get(self, key: K) -> V | None:
        entry = self._entries.get(key)
        if entry is not None:
            value, expires_at = entry
            if expires_at is None or expires_at > self._clock():
                self._entries.move_to_end(key)
                self._hits += 1
                return value
            del self._entries[key]
        self._misses += 1
        return None

    def put(self, key: K, value: V, *, ttl_seconds: float | None = None) -> None:
        if self._max_entries == 0:
            return
        if ttl_seconds is not None and ttl_seconds <= 0:
            # Already expired: the older value must not stay behind it.
            self.delete(key)
            return
        expires_at = None if ttl_seconds is None else self._clock() + ttl_seconds
        self._entries[key] = (value, expires_at)
        self._entries.move_to_end(key)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)
            self._evictions += 1

    def delete(self, key: K) -> None:
        self._entries.pop(key, None)

    def clear(self) -> None:
        self._entries.clear()

    def stats(self) -> MemoStats:
        return MemoStats(self._hits, self._misses, self._evictions, len(self._entries))

    def __len__(self) -> int:
        return len(self._entries)
