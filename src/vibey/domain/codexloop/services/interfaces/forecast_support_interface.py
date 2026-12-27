# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ForecastSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.available import Available
    from vibey.domain.codexloop.models.burn_rate import BurnRate
    from vibey.domain.codexloop.models.capacity_forecast import CapacityForecast
    from vibey.domain.codexloop.models.wind_down import WindDown
    from vibey.domain.codexloop.models.wind_down_policy import WindDownPolicy


@runtime_checkable
class ForecastSupportInterface(Protocol):
    @staticmethod
    def forecast(
        available: Available,
        *,
        turns_spent: int,
        max_turns: int | None = ...,
        dollars_spent: float = ...,
        max_dollars: float | None = ...,
        observed: BurnRate | None = ...,
        capacity_as_of: datetime | None = ...,
        capacity_resets_at: datetime | None = ...,
        now: datetime,
        policy: WindDownPolicy | None = ...,
    ) -> CapacityForecast:
        """Project remaining capacity."""
        ...

    @staticmethod
    def should_wind_down(
        projection: CapacityForecast, policy: WindDownPolicy, *, turns_spent: int
    ) -> WindDown | None:
        """Decide whether to hand off now rather than risk being cut off mid-turn."""
        ...
