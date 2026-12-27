# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Subscription` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.renewable_resource import RenewableResource


@runtime_checkable
class SubscriptionInterface(Protocol):
    @staticmethod
    def ensure_resource(
        *,
        operation: str,
        list_fn: Callable[[], list[RenewableResource[Any]]],
        create_fn: Callable[[], RenewableResource[Any]],
        match_fn: Callable[[RenewableResource[Any]], bool] = ...,
    ) -> RenewableResource[Any]:
        """Idempotent find-or-create."""
        ...

    @staticmethod
    def renewal_loop(
        resource: RenewableResource[Any],
        *,
        stop_event: threading.Event,
        renew_fn: Callable[[str], RenewableResource[Any]],
        recreate_fn: Callable[[], RenewableResource[Any]] | None = ...,
        interval_seconds: float,
        operation: str,
        gone_exception: type[BaseException] = ...,
        counter_namespace: str = ...,
    ) -> None:
        """Long-running renewal thread body. Sleeps in ≤ 5 s slices."""
        ...
