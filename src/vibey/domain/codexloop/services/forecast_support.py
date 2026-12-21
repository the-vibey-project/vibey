# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from vibey.domain.codexloop.models.available import Available
from vibey.domain.codexloop.models.burn_rate import BurnRate
from vibey.domain.codexloop.models.rate_limit_window import RateLimitWindow
from vibey.domain.codexloop.models.wind_down_policy import WindDownPolicy
from vibey.domain.codexloop.services.interfaces.forecast_support_interface import (
    ForecastSupportInterface,
)

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.capacity_forecast import CapacityForecast
    from vibey.domain.codexloop.models.wind_down import WindDown
    from vibey.domain.codexloop.services.headroom import Headroom


class ForecastSupport(ForecastSupportInterface):
    """Forecasting how much capacity is left, so a run can stop *before* it runs out.

    The existing capacity states answer "am I blocked right now?". By the time one
    says yes it is too late to hand off cleanly: the snapshot, the stop summary and
    the final save point all need capacity to produce. This module answers the
    earlier question -- "am I about to be blocked?" -- so the wind-down happens
    while there is still room to do it properly.

    Pure. Five laws hold regardless of vendor, each one a test:

    F1  Unknown is never exhausted. A missing vendor field must not stop a run.
        This is the counterpart of "a credits balance has no clock": we do not
        invent a number we were not given.
    F2  Stale degrades to unknown, not to stale. Utilization arrives on an event;
        between events it is a lie, so past `max_staleness` it becomes unknown.
    F3  Never before the first completed turn. Otherwise a run that starts at 90%
        utilization hands off an empty brief, and engines pass nothing to each
        other forever.
    F4  Monotone. Lowering any headroom can never turn a wind-down back off.
    F5  The binding dimension is the minimum *known* one -- never the minimum
        including unknowns.
    """

    UNKNOWN = None

    @staticmethod
    def _window_headroom(
        window: RateLimitWindow | None,
        *,
        label: str,
        as_of: datetime | None,
        fallback_resets_at: datetime | None = None,
    ) -> Headroom:
        from vibey.domain.codexloop.services.headroom import Headroom

        if window is None or window.remaining_percent is None:
            return Headroom(ForecastSupport.UNKNOWN, label, as_of, fallback_resets_at)
        resets = window.resets_at or fallback_resets_at
        return Headroom(window.remaining_percent / 100.0, label, as_of, resets)

    @staticmethod
    def _vendor_headrooms(
        available: Available,
        *,
        now: datetime,
        as_of: datetime | None,
        resets_at: datetime | None = None,
    ) -> tuple[Headroom, ...]:
        """Vendor-reported headroom, from the plan windows the app-server reports.

        ``remaining_percent`` is a real number from a real RPC rather than
        something inferred, which makes this the strongest forecast of the four
        runners.
        """
        from vibey.domain.codexloop.services.headroom import Headroom

        del now
        windows = available.plan_windows
        if windows is None:
            return (Headroom(ForecastSupport.UNKNOWN, "window:primary", as_of, resets_at),)
        return (
            ForecastSupport._window_headroom(
                windows.primary, label="window:primary", as_of=as_of, fallback_resets_at=resets_at
            ),
            ForecastSupport._window_headroom(
                windows.secondary,
                label="window:secondary",
                as_of=as_of,
                fallback_resets_at=resets_at,
            ),
        )

    @staticmethod
    def _budget_headrooms(
        *,
        turns_spent: int,
        max_turns: int | None,
        dollars_spent: float,
        max_dollars: float | None,
    ) -> tuple[Headroom, ...]:
        """Budget caps are exact, so they never go stale and carry no as_of."""
        from vibey.domain.codexloop.services.headroom import Headroom

        dimensions: list[Headroom] = []
        if max_turns is not None and max_turns > 0:
            remaining = max(0, max_turns - turns_spent) / max_turns
            dimensions.append(Headroom(remaining, "turns"))
        else:
            dimensions.append(Headroom(ForecastSupport.UNKNOWN, "turns"))
        if max_dollars is not None and max_dollars > 0:
            remaining = max(0.0, max_dollars - dollars_spent) / max_dollars
            dimensions.append(Headroom(remaining, "dollars"))
        else:
            dimensions.append(Headroom(ForecastSupport.UNKNOWN, "dollars"))
        return tuple(dimensions)

    @staticmethod
    def _binding(dimensions: tuple[Headroom, ...]) -> Headroom:
        """F5: the tightest *known* dimension, or an unknown one if none are."""
        from vibey.domain.codexloop.services.headroom import Headroom

        known = [d for d in dimensions if d.known]
        if not known:
            return dimensions[0] if dimensions else Headroom(ForecastSupport.UNKNOWN, "none")
        return min(known, key=lambda d: d.fraction if d.fraction is not None else 1.0)

    @staticmethod
    def forecast(
        available: Available,
        *,
        turns_spent: int,
        max_turns: int | None = None,
        dollars_spent: float = 0.0,
        max_dollars: float | None = None,
        observed: BurnRate | None = None,
        capacity_as_of: datetime | None = None,
        capacity_resets_at: datetime | None = None,
        now: datetime,
        policy: WindDownPolicy | None = None,
    ) -> CapacityForecast:
        """Project remaining capacity.

        Takes ``Available`` specifically, not the whole capacity union. That is the
        enforcement mechanism for the rule that vendor utilization is informational
        and must never itself block a turn: forecasting only ever runs when the
        vendor has already said we are *not* blocked, and it decides whether to
        stop after a turn completes rather than whether to send one.
        """
        from vibey.domain.codexloop.models.capacity_forecast import CapacityForecast

        active = policy or WindDownPolicy()
        dimensions = tuple(
            h.staled(now=now, max_staleness=active.max_staleness)
            for h in ForecastSupport._vendor_headrooms(
                available, now=now, as_of=capacity_as_of, resets_at=capacity_resets_at
            )
        ) + ForecastSupport._budget_headrooms(
            turns_spent=turns_spent,
            max_turns=max_turns,
            dollars_spent=dollars_spent,
            max_dollars=max_dollars,
        )
        binding = ForecastSupport._binding(dimensions)

        turns_left: float | None = None
        if max_turns is not None and max_turns > 0:
            turns_left = float(max(0, max_turns - turns_spent))
        if (
            observed is not None
            and max_dollars is not None
            and (per_turn := observed.dollars_per_turn)
            and per_turn > 0
        ):
            by_dollars = max(0.0, max_dollars - dollars_spent) / per_turn
            turns_left = by_dollars if turns_left is None else min(turns_left, by_dollars)

        seconds_until_reset: float | None = None
        resets = [d.resets_at for d in dimensions if d.resets_at is not None]
        if resets:
            seconds_until_reset = max(0.0, (min(resets) - now).total_seconds())

        return CapacityForecast(
            binding=binding,
            dimensions=dimensions,
            turns_until_exhaustion=turns_left,
            seconds_until_reset=seconds_until_reset,
        )

    @staticmethod
    def should_wind_down(
        projection: CapacityForecast,
        policy: WindDownPolicy,
        *,
        turns_spent: int,
    ) -> WindDown | None:
        """Decide whether to hand off now rather than risk being cut off mid-turn."""
        from vibey.domain.codexloop.models.wind_down import WindDown

        if not policy.enabled:
            return None
        # F3: an engine must do some work before it can hand any over.
        if turns_spent < 1:
            return None
        # F1: unknown is not exhausted.
        if not projection.known:
            return None

        for dimension in projection.dimensions:
            fraction = dimension.fraction
            if fraction is None:
                continue
            # Turns are covered by the reserve check below, which is expressed in
            # turns remaining rather than as a fraction of the cap.
            if dimension.source == "turns" and policy.min_turns_reserve > 0:
                continue
            if fraction <= policy.headroom_floor:
                return WindDown(reason=f"headroom:{dimension.source}", forecast=projection)

        if (
            projection.turns_until_exhaustion is not None
            and projection.turns_until_exhaustion <= policy.min_turns_reserve
        ):
            return WindDown(reason="turn_reserve", forecast=projection)
        return None
