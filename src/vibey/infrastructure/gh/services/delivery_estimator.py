# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.grade import Grade
from vibey.infrastructure.gh.models.phi_config import PhiConfig
from vibey.infrastructure.gh.models.phi_fit import PhiFit
from vibey.infrastructure.gh.models.prediction import Prediction
from vibey.infrastructure.gh.services.graded_estimator import GradedEstimator
from vibey.infrastructure.gh.services.interfaces.billing_usage_interface import (
    BillingUsageInterface,
)
from vibey.infrastructure.gh.services.interfaces.delivery_estimator_interface import (
    DeliveryEstimatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.work_history_interface import WorkHistoryInterface
from vibey.infrastructure.gh.services.phi_fitter import PhiFitter
from vibey.infrastructure.gh.services.repair_ranker import RepairRanker
from vibey.infrastructure.gh.services.state_vector import StateVector

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.billing_forecast import BillingForecast
from vibey.infrastructure.gh.services.billing_usage import BillingUsage
from vibey.infrastructure.gh.services.delivery_estimate import DeliveryEstimate
from vibey.infrastructure.gh.services.delivery_forecast import DeliveryForecast
from vibey.infrastructure.gh.services.delivery_track_record import DeliveryTrackRecord


class DeliveryEstimator(DeliveryEstimatorInterface):
    """Calculates a forecast and grades prior per-unit predictions."""

    def __init__(
        self,
        *,
        phi: PhiConfig | None = None,
        estimator: GradedEstimator | None = None,
    ) -> None:
        self._phi = phi or PhiConfig()
        self._estimator = estimator or GradedEstimator()

    def calculate(
        self,
        history: WorkHistoryInterface,
        actual: BillingUsageInterface,
        *,
        state: StateVector,
        recorded_at: str,
        source_fingerprint: str,
        prior_records: Sequence[Mapping[str, object]] = (),
        assumptions: Sequence[str] = (),
        problems: Sequence[str] = (),
        phi_fit: PhiFit | None = None,
    ) -> DeliveryForecast:
        low_rate, high_rate = self._rates(history)
        fit = PhiFitter().fit(()) if phi_fit is None else phi_fit
        phi_entries = tuple(self._coordinate_phi(coordinate) for coordinate in state.coordinates)
        phi_product = math.prod(entry[2] for entry in phi_entries)
        base_low, base_high = self._base_days(history.remaining_units, low_rate, high_rate)
        time_low = None if base_low is None else base_low * phi_product
        time_high = None if base_high is None else base_high * phi_product
        planned_low = self._planned_usage(
            actual,
            history,
            time_low,
            time_is_days=True,
        )
        planned_high = self._planned_usage(
            actual,
            history,
            time_high,
            time_is_days=True,
        )
        if time_low is None:
            fallback_low = self._per_unit_seconds(actual, history)
            planned_low = self._replace_elapsed(planned_low, fallback_low)
        if time_high is None:
            fallback_high = self._per_unit_seconds(actual, history)
            planned_high = self._replace_elapsed(planned_high, fallback_high)
        completion_low = self._sum_usage(actual, planned_low)
        completion_high = self._sum_usage(actual, planned_high)
        unknowns = self._unknowns(planned_low, history.remaining_units)
        if time_low is None:
            unknowns.append("elapsed_seconds: no historical throughput band")
        track = self._track_record(prior_records, history, actual)
        derived_assumptions = [
            "remaining work is open non-PR issues plus open PRs, weighted by size labels",
            "completed work is merged PRs, weighted by the same size labels",
            "throughput band is the observed mean/median merged work-unit rate per active merge day",
            (
                f"phi_i uses ((1-floor) / max(value-floor, epsilon))^exponent for measured"
                f" coordinates; floor={self._phi.floor:g}, epsilon={self._phi.epsilon:g},"
                f" exponent={self._phi.exponent:g}"
            ),
            f"unknown material coordinates use phi={self._phi.unknown_factor:g}",
            "planned billing dimensions scale observed cumulative usage by remaining/completed work",
        ]
        all_assumptions = tuple(dict.fromkeys((*assumptions, *derived_assumptions)))
        return DeliveryForecast(
            recorded_at=recorded_at,
            source_fingerprint=source_fingerprint,
            history=DeliveryEstimate._as_history(history),
            actual_usage=DeliveryEstimate._as_usage(actual),
            billing=BillingForecast(
                actual=DeliveryEstimate._as_usage(actual),
                planned_low=planned_low,
                planned_high=planned_high,
                completion_low=completion_low,
                completion_high=completion_high,
                unknowns=tuple(dict.fromkeys(unknowns)),
            ),
            state=state,
            phi_product=round(phi_product, 8),
            time_days_low=DeliveryEstimate._rounded(time_low),
            time_days_high=DeliveryEstimate._rounded(time_high),
            first_repair=tuple(c.coordinate for c in RepairRanker().rank(state.coordinates, fit)),
            phi_fit=fit,
            track_record=track,
            assumptions=all_assumptions,
            problems=tuple(problems),
            phi=phi_entries,
        )

    def _coordinate_phi(self, coordinate: Coordinate) -> tuple[str, float | None, float]:
        value = coordinate.value
        if value is None:
            return coordinate.name, None, self._phi.unknown_factor
        dilation = PhiFitter.dilation(
            value, floor=self._phi.floor, epsilon=self._phi.epsilon, exponent=self._phi.exponent
        )
        return coordinate.name, value, round(dilation, 8)

    @staticmethod
    def _rates(history: WorkHistoryInterface) -> tuple[float | None, float | None]:
        rates = tuple(
            rate
            for rate in (history.mean_units_per_merge_day, history.median_units_per_merge_day)
            if rate is not None and rate > 0
        )
        return (None, None) if not rates else (min(rates), max(rates))

    @staticmethod
    def _base_days(
        remaining: float, low_rate: float | None, high_rate: float | None
    ) -> tuple[float | None, float | None]:
        if remaining <= 0:
            return 0.0, 0.0
        if low_rate is None or high_rate is None:
            return None, None
        return remaining / high_rate, remaining / low_rate

    def _planned_usage(
        self,
        actual: BillingUsageInterface,
        history: WorkHistoryInterface,
        time_days: float | None,
        *,
        time_is_days: bool,
    ) -> BillingUsage:
        values: dict[str, float | int | None] = {}
        for field in DeliveryEstimate.BILLING_USAGE_FIELDS:
            raw = getattr(actual, field)
            if history.remaining_units <= 0:
                value: float | int | None = 0
            elif field == "elapsed_seconds" and time_days is not None and time_is_days:
                value = time_days * 86_400
            elif raw is None or history.completed_units <= 0:
                value = None
            else:
                value = raw / history.completed_units * history.remaining_units
                if field not in {"elapsed_seconds", "dollars", "generation_seconds"}:
                    value = round(value)
            values[field] = value
        return DeliveryEstimate._usage_from_values(values)

    @staticmethod
    def _replace_elapsed(usage: BillingUsage, seconds_per_unit: float | None) -> BillingUsage:
        if usage.elapsed_seconds is not None or seconds_per_unit is None:
            return usage
        return replace(usage, elapsed_seconds=seconds_per_unit)

    @staticmethod
    def _per_unit_seconds(
        actual: BillingUsageInterface, history: WorkHistoryInterface
    ) -> float | None:
        if actual.elapsed_seconds is None or history.completed_units <= 0:
            return None
        return actual.elapsed_seconds / history.completed_units * history.remaining_units

    @staticmethod
    def _sum_usage(first: BillingUsageInterface, second: BillingUsageInterface) -> BillingUsage:
        values: dict[str, float | int | None] = {}
        for field in DeliveryEstimate.BILLING_USAGE_FIELDS:
            left, right = getattr(first, field), getattr(second, field)
            if left is None or right is None:
                values[field] = None
            else:
                total = left + right
                values[field] = round(total, 8) if isinstance(total, float) else int(total)
        return DeliveryEstimate._usage_from_values(values)

    @staticmethod
    def _unknowns(usage: BillingUsageInterface, remaining: float) -> list[str]:
        if remaining <= 0:
            return []
        return [
            field
            for field in DeliveryEstimate.BILLING_USAGE_FIELDS
            if getattr(usage, field) is None
        ]

    def _track_record(
        self,
        prior_records: Sequence[Mapping[str, object]],
        history: WorkHistoryInterface,
        actual: BillingUsageInterface,
    ) -> DeliveryTrackRecord:
        grades: dict[str, list[Grade]] = {
            field: [] for field in DeliveryEstimate.BILLING_USAGE_FIELDS
        }
        for record in prior_records:
            previous = self._prior_values(record)
            if previous is None:
                for field_grades in grades.values():
                    field_grades.append(Grade(None, 0.0, "none", 0))
                continue
            previous_units, previous_completed, planned, previous_actual = previous
            completed_since = history.completed_units - previous_completed
            if completed_since <= 0:
                for field_grades in grades.values():
                    field_grades.append(Grade(None, 0.0, "none", 0))
                continue
            for field, field_grades in grades.items():
                previous_plan = DeliveryEstimate._number(planned.get(field))
                delta = self._delta(
                    DeliveryEstimate._number(getattr(actual, field)),
                    DeliveryEstimate._number(previous_actual.get(field)),
                )
                if previous_plan is None or previous_units <= 0 or delta is None:
                    field_grades.append(Grade(None, 0.0, "none", 0))
                    continue
                prediction = Prediction(
                    previous_plan / previous_units,
                    0.0,
                    "ledger-per-unit",
                    1,
                    "prior forecast",
                )
                field_grades.append(self._estimator.grade(prediction, delta / completed_since))
        records = {
            field: self._estimator.track_record(field_grades)
            for field, field_grades in grades.items()
        }
        return DeliveryTrackRecord(
            time=records["elapsed_seconds"],
            dollars=records["dollars"],
            dimension_records=tuple(records.items()),
        )

    @staticmethod
    def _prior_values(
        record: Mapping[str, object],
    ) -> tuple[float, float, Mapping[str, object], Mapping[str, object]] | None:
        history = record.get("history")
        billing = record.get("billing")
        if not isinstance(history, Mapping) or not isinstance(billing, Mapping):
            return None
        units = history.get("work_units")
        if not isinstance(units, Mapping):
            return None
        previous_units = DeliveryEstimate._number(units.get("remaining"))
        previous_completed = DeliveryEstimate._number(units.get("completed"))
        if previous_units is None or previous_completed is None:
            return None
        planned = billing.get("planned_low")
        actual = billing.get("actual")
        if not isinstance(planned, Mapping) or not isinstance(actual, Mapping):
            return None
        return previous_units, previous_completed, planned, actual

    @staticmethod
    def _delta(current: float | None, previous: float | None) -> float | None:
        if current is None or previous is None:
            return None
        return max(0.0, current - previous)
