# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.services.interfaces.ratelimit_interface import (
    RatelimitInterface,
)
from vibey.infrastructure.bootstrap.services.token_bucket import TokenBucket


class Ratelimit(RatelimitInterface):
    """In-process token-bucket rate limiter.

    Belt-and-suspenders for L7 rate limiting at ingress (Istio EnvoyFilter is
    fine; this defends against a sidecar-wedged or local-dev scenario where the
    ingress filter isn't in the path).

    The :func:`fastapi_rate_limit` helper builds a dependency callable that
    returns 429 with an empty body on rejection — detail strings leak budget
    state.
    """

    @staticmethod
    def fastapi_rate_limit(
        bucket: TokenBucket,
        *,
        detail: str | None = None,
    ) -> Callable[..., Any]:
        """FastAPI dependency factory. 429 + empty body on rejection.

        ``detail`` is intentionally ignored by default — leak-resistant. Passing
        a string opts into showing it (not recommended for public endpoints).
        """

        async def _check() -> None:
            if bucket.consume(1.0):
                return
            from fastapi import HTTPException  # type: ignore[import-not-found]

            raise HTTPException(status_code=429, detail=detail)

        return _check

    @staticmethod
    def webhook_bucket(*, name: str = "webhook") -> TokenBucket:
        """Preset for Microsoft-Graph-style webhooks: 240 burst, 4/s sustained."""
        return TokenBucket(budget=240.0, refill_per_second=4.0, name=name)

    @staticmethod
    def admin_bucket(*, name: str = "admin") -> TokenBucket:
        """Preset for manual-trigger endpoints: 30 burst, 0.5/s sustained."""
        return TokenBucket(budget=30.0, refill_per_second=0.5, name=name)
