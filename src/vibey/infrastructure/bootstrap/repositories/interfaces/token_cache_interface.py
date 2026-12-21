# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TokenCache` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class TokenCacheInterface(Protocol):
    @staticmethod
    def get_cached_token(tenant_id: str, scope: str) -> str | None:
        """Return a cached token for *(tenant_id, scope)* or ``None``."""
        ...

    @staticmethod
    def cache_token(tenant_id: str, scope: str, token: str, expires_at: float) -> None:
        """Store *token* in the cache under *(tenant_id, scope)*."""
        ...

    @staticmethod
    def invalidate(tenant_id: str | None = ...) -> None:
        """Invalidate cache entries."""
        ...
