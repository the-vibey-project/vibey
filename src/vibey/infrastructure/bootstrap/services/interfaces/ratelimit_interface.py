# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Ratelimit` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.services.interfaces.token_bucket_interface import (
        TokenBucketInterface,
    )


@runtime_checkable
class RatelimitInterface(Protocol):
    @staticmethod
    def fastapi_rate_limit(
        bucket: TokenBucketInterface, *, detail: str | None = ...
    ) -> Callable[..., Any]:
        """FastAPI dependency factory. 429 + empty body on rejection."""
        ...

    @staticmethod
    def webhook_bucket(*, name: str = ...) -> TokenBucketInterface:
        """Preset for Microsoft-Graph-style webhooks: 240 burst, 4/s sustained."""
        ...

    @staticmethod
    def admin_bucket(*, name: str = ...) -> TokenBucketInterface:
        """Preset for manual-trigger endpoints: 30 burst, 0.5/s sustained."""
        ...
