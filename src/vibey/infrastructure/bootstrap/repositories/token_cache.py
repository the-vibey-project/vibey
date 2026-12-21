# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time

from vibey.infrastructure.bootstrap.repositories.interfaces.token_cache_interface import (
    TokenCacheInterface,
)
from vibey.infrastructure.bootstrap.services.counters import Counters


class TokenCache(TokenCacheInterface):
    """In-process LRU/TTL cache for ``(tenant_id, scope) -> token`` pairs.

    Tokens are considered stale when they are within
    ``_TOKEN_EARLY_REFRESH_SECS`` (5 minutes) of their ``expires_at``
    timestamp.  The maximum number of entries is controlled by the
    ``TOKEN_CACHE_MAX_SIZE`` environment variable (default 500).

    All methods are thread-safe.  This class is a namespace — it wraps
    module-level state so the cache can be reset between tests.
    """

    @staticmethod
    def get_cached_token(tenant_id: str, scope: str) -> str | None:
        """Return a cached token for *(tenant_id, scope)* or ``None``.

        Returns ``None`` when no entry exists or the token is within
        5 minutes of expiry (triggering an early refresh).
        """
        from vibey.infrastructure.bootstrap.services.identity import Identity

        key = (tenant_id, scope)
        with Identity._TOKEN_CACHE_LOCK:
            entry = Identity._TOKEN_CACHE.get(key)
        if entry is None:
            return None
        if time.time() >= entry["expires_at"] - Identity._TOKEN_EARLY_REFRESH_SECS:
            # Stale — caller should refresh.
            return None
        return str(entry["token"])

    @staticmethod
    def cache_token(
        tenant_id: str,
        scope: str,
        token: str,
        expires_at: float,
    ) -> None:
        """Store *token* in the cache under *(tenant_id, scope)*.

        If the cache is at capacity the oldest entry (by insertion order,
        since Python 3.7+ dicts are ordered) is evicted first.
        """
        from vibey.infrastructure.bootstrap.services.identity import Identity

        key = (tenant_id, scope)
        with Identity._TOKEN_CACHE_LOCK:
            # Evict oldest entry when at capacity (LRU-lite via insertion order).
            max_size = Identity._token_cache_max_size()
            if key not in Identity._TOKEN_CACHE and len(Identity._TOKEN_CACHE) >= max_size:
                oldest_key = next(iter(Identity._TOKEN_CACHE))
                del Identity._TOKEN_CACHE[oldest_key]
                Counters.bump_counter("identity.token_cache.evicted")
            Identity._TOKEN_CACHE[key] = {"token": token, "expires_at": expires_at}
        Counters.bump_counter("identity.token_cache.stored")

    @staticmethod
    def invalidate(tenant_id: str | None = None) -> None:
        """Invalidate cache entries.

        Args:
            tenant_id: When supplied, only entries for this tenant are
                removed.  When ``None``, the entire cache is cleared.
        """
        from vibey.infrastructure.bootstrap.services.identity import Identity

        with Identity._TOKEN_CACHE_LOCK:
            if tenant_id is None:
                Identity._TOKEN_CACHE.clear()
                Counters.bump_counter("identity.token_cache.invalidated_all")
            else:
                keys_to_remove = [k for k in Identity._TOKEN_CACHE if k[0] == tenant_id]
                for k in keys_to_remove:
                    del Identity._TOKEN_CACHE[k]
                Counters.bump_counter(f"identity.token_cache.invalidated.{tenant_id}")
