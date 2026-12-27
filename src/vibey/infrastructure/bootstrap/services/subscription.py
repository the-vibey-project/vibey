# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from vibey.infrastructure.bootstrap.models.renewable_resource import RenewableResource
from vibey.infrastructure.bootstrap.models.subscription_gone import SubscriptionGone
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.decorators import Decorators
from vibey.infrastructure.bootstrap.services.interfaces.subscription_interface import (
    SubscriptionInterface,
)


class Subscription(SubscriptionInterface):
    """Generic external-resource renewal loop pattern.

    Generalized from the Microsoft Graph webhook subscription lifecycle but
    applicable to any resource that has an expiration and might be reaped
    upstream before its declared lifetime ends.

    Sleep slices in the renewal loop are bounded at 5 s so SIGTERM lands
    promptly — Kubernetes default grace period is 30 s.
    """

    _logger = logging.getLogger(__name__)

    _MAX_SLEEP_SLICE_SECONDS = 5.0

    @staticmethod
    def _fire_critical_alert(operation: str, exc: BaseException, dedup_suffix: str) -> None:
        try:
            from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
            from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

            Dispatcher.alert_dev_team(
                AlertSeverity.CRITICAL,
                subject=f"{operation}: {dedup_suffix}",
                context={
                    "operation": operation,
                    "exception_type": type(exc).__name__,
                    "error": str(exc)[:500],
                },
                dedup_key=f"{operation}:{dedup_suffix}",
            )
        except Exception:
            pass

    @staticmethod
    @Decorators.traced(operation="subscription.ensure_resource", alert_on_error="error")
    def ensure_resource[R](
        *,
        operation: str,
        list_fn: Callable[[], list[RenewableResource[R]]],
        create_fn: Callable[[], RenewableResource[R]],
        match_fn: Callable[[RenewableResource[R]], bool] = lambda r: True,
    ) -> RenewableResource[R]:
        """Idempotent find-or-create.

        1. Iterate the existing resources via ``list_fn``; return the first one
           matching ``match_fn``.
        2. Otherwise, mint a new one via ``create_fn``.
        """
        existing = list_fn() or []
        for resource in existing:
            if match_fn(resource):
                Subscription._logger.info(
                    "resource found",
                    extra={
                        "operation": operation,
                        "resource_id": resource.id,
                    },
                )
                return resource
        created = create_fn()
        Subscription._logger.info(
            "resource created",
            extra={"operation": operation, "resource_id": created.id},
        )
        return created

    @staticmethod
    def renewal_loop[R](
        resource: RenewableResource[R],
        *,
        stop_event: threading.Event,
        renew_fn: Callable[[str], RenewableResource[R]],
        recreate_fn: Callable[[], RenewableResource[R]] | None = None,
        interval_seconds: float,
        operation: str,
        gone_exception: type[BaseException] = SubscriptionGone,
        counter_namespace: str = "subscription",
    ) -> None:
        """Long-running renewal thread body. Sleeps in ≤ 5 s slices."""

        def _slept_through(total: float) -> bool:
            """Sleep ``total`` seconds in ≤ 5 s slices; return True if not stopped."""
            remaining = total
            while remaining > 0:
                slice_s = min(Subscription._MAX_SLEEP_SLICE_SECONDS, remaining)
                if stop_event.wait(slice_s):
                    return False
                remaining -= slice_s
            return True

        while True:
            if not _slept_through(interval_seconds):
                return
            try:
                updated = renew_fn(resource.id)
                if updated is not None:
                    resource = updated
            except gone_exception as exc:
                if recreate_fn is None:
                    Subscription._logger.error(
                        "%s: resource gone and no recreate handler",
                        operation,
                        exc_info=True,
                    )
                    Subscription._fire_critical_alert(
                        operation, exc, "resource gone and no recreate handler"
                    )
                    return
                try:
                    resource = recreate_fn()
                    Counters.bump_counter(f"{counter_namespace}.recreated")
                    Subscription._logger.info(
                        "renewal_loop recreated resource",
                        extra={
                            "operation": operation,
                            "resource_id": resource.id,
                        },
                    )
                except Exception as recreate_exc:  # noqa: BLE001
                    Subscription._logger.exception("%s: recreate failed", operation)
                    Subscription._fire_critical_alert(
                        operation, recreate_exc, "recreate handler raised"
                    )
                    return
            except Exception as exc:  # noqa: BLE001
                Subscription._logger.exception("%s: renewal raised", operation)
                Subscription._fire_critical_alert(
                    operation, exc, f"renewal raised {type(exc).__name__}"
                )
                return
