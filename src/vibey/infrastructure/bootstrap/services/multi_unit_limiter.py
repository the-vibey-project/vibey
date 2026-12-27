# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.services.interfaces.multi_unit_limiter_interface import (
    MultiUnitLimiterInterface,
)
from vibey.infrastructure.bootstrap.services.token_bucket import TokenBucket


class MultiUnitLimiter(MultiUnitLimiterInterface):
    """Multi-unit sliding window limiter (pages/records/seconds/chars/calls)."""

    def __init__(
        self,
        *,
        limits: dict[str, tuple[float, float]],
        fail_closed: bool | None = None,
        name: str = "multi",
    ) -> None:
        self._buckets = {
            unit: TokenBucket(budget=budget, refill_per_second=refill, name=f"{name}.{unit}")
            for unit, (budget, refill) in limits.items()
        }
        if fail_closed is None:
            import os

            fail_closed = os.environ.get("RATE_LIMIT_FAIL_CLOSED", "0") == "1"
        self._fail_closed = fail_closed

    def allow(self, unit: str, amount: float = 1.0) -> bool:
        bucket = self._buckets.get(unit)
        if bucket is None:
            return not self._fail_closed
        return bucket.consume(amount)
