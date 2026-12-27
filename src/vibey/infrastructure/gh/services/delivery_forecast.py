# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.phi_fit import PhiFit
from vibey.infrastructure.gh.services.interfaces.billing_usage_interface import (
    BillingUsageInterface,
)
from vibey.infrastructure.gh.services.interfaces.delivery_forecast_interface import (
    DeliveryForecastInterface,
)
from vibey.infrastructure.gh.services.state_vector import StateVector

if TYPE_CHECKING:
    pass
from vibey.infrastructure.gh.services.billing_forecast import BillingForecast
from vibey.infrastructure.gh.services.billing_usage import BillingUsage
from vibey.infrastructure.gh.services.delivery_estimate import DeliveryEstimate
from vibey.infrastructure.gh.services.delivery_track_record import DeliveryTrackRecord
from vibey.infrastructure.gh.services.work_history import WorkHistory


@dataclass(frozen=True, slots=True)
class DeliveryForecast(DeliveryForecastInterface):
    recorded_at: str
    source_fingerprint: str
    history: WorkHistory
    actual_usage: BillingUsage
    billing: BillingForecast
    state: StateVector
    phi_product: float
    time_days_low: float | None
    time_days_high: float | None
    first_repair: tuple[str, ...]
    track_record: DeliveryTrackRecord
    phi: tuple[tuple[str, float | None, float], ...] = ()
    assumptions: tuple[str, ...] = ()
    problems: tuple[str, ...] = ()
    phi_fit: PhiFit | None = None
    publish_billing: bool = False
    billing_problems: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "schema": "vibey-delivery-forecast/v1",
            "recorded_at": self.recorded_at,
            "source_fingerprint": self.source_fingerprint,
            "history": self.history.as_dict(),
            "time": {
                "days_low": self.time_days_low,
                "days_high": self.time_days_high,
                "phi_product": self.phi_product,
                "first_repair": list(self.first_repair),
                "phi_fit": None if self.phi_fit is None else self.phi_fit.to_dict(),
            },
            "billing": self.billing.as_dict(),
            "materials": [
                {
                    "coordinate": coordinate.name,
                    "value": coordinate.value,
                    "distance": coordinate.distance,
                    "source": coordinate.source,
                    "phi": {name: dilation for name, _value, dilation in self.phi}.get(
                        coordinate.name
                    ),
                }
                for coordinate in self.state.coordinates
            ],
            "track_record": self.track_record.as_dict(),
            "assumptions": list(self.assumptions),
            "problems": list(self.problems),
        }

    def event_payload(self) -> Mapping[str, object]:
        """The safe, replayable payload for ``DeliveryEstimateRecorded``.

        Unless billing is published, nothing derived from the billing ledger is in it: no
        total, no plan, no grade and no problem that counts its records (#1560).
        """
        document = self.as_dict()
        if self.publish_billing:
            return document
        document["billing"] = {"published": False, "measured": self._billing_measured()}
        document["track_record"] = {"published": False}
        document["problems"] = list(self._public_problems())
        return document

    def published_lines(self) -> list[str]:
        """`lines()` as a report or summary may carry them."""
        if self.publish_billing:
            return self.lines()
        private = ("vibey-gh forecast: billing ", "vibey-gh forecast: track record:")
        said = (
            "measured where this was recorded; totals are not published"
            if self._billing_measured()
            else "not measured where this was recorded; no billing ledger was read"
        )
        shown = replace(self, problems=self._public_problems()).lines()
        kept = [line for line in shown if not line.startswith(private)]
        return [*kept[:2], f"vibey-gh forecast: billing: {said}", *kept[2:]]

    def _billing_measured(self) -> bool:
        return any(
            getattr(self.billing.actual, field) is not None
            for field in DeliveryEstimate.BILLING_USAGE_FIELDS
        )

    def _public_problems(self) -> tuple[str, ...]:
        return tuple(p for p in self.problems if p not in self.billing_problems)

    def lines(self) -> list[str]:
        headline = "vibey-gh forecast:"
        remaining = f"{self.history.remaining_units:g} work unit(s) remain"
        if self.time_days_low is None or self.time_days_high is None:
            time_line = "time: unknown — no measured throughput band"
        else:
            time_line = (
                f"time: {self.time_days_low:.2f}–{self.time_days_high:.2f} active day(s)"
                f" after φ={self.phi_product:.3g}"
            )
        actual = self._usage_line(self.billing.actual)
        planned = self._usage_line(self.billing.planned_low, high=self.billing.planned_high)
        track = self.track_record.as_dict()
        dimension_track = ", ".join(
            f"{name}={record.graded} graded/{record.ungraded} ungraded"
            for name, record in self.track_record.dimensions.items()
        )
        out = [
            f"{headline} {remaining}; {self.history.completed_units:g} completed",
            f"{headline} {time_line}",
            f"{headline} billing actual: {actual}",
            f"{headline} billing planned: {planned}",
            f"{headline} track record: time={track['time']}; dollars={track['dollars']}",
            f"{headline} billing track records: {dimension_track or 'none yet'}",
            f"{headline} materials measured: {self.state.measured}/18",
        ]
        if self.phi_fit is None or not self.phi_fit.fitted:
            why = "no graded runs read" if self.phi_fit is None else self.phi_fit.reason
            out.append(f"{headline} first repair: no gradient yet: {why}")
        elif self.first_repair:
            out.append(f"{headline} first repair candidates: {', '.join(self.first_repair)}")
        else:
            out.append(f"{headline} first repair: nothing measured below peak")
        if self.billing.unknowns:
            out.append(f"{headline} billing unknowns: {', '.join(self.billing.unknowns)}")
        for problem in self.problems:
            out.append(f"{headline} source problem: {problem}")
        return out

    @staticmethod
    def _usage_line(
        low: BillingUsageInterface, *, high: BillingUsageInterface | None = None
    ) -> str:
        high = low if high is None else high
        parts: list[str] = []
        for field in DeliveryEstimate.BILLING_USAGE_FIELDS:
            first = getattr(low, field)
            last = getattr(high, field)
            if first is None:
                shown = "unknown"
            elif first == last:
                shown = str(first)
            else:
                shown = f"{first}–{last}"
            parts.append(f"{field}={shown}")
        return ", ".join(parts)
