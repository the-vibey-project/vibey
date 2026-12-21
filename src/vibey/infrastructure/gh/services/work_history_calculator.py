# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.delivery_history_calculator_interface import (
    DeliveryHistoryCalculatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.delivery_source_snapshot_interface import (
    DeliverySourceSnapshotInterface,
)

if TYPE_CHECKING:
    pass
from vibey.infrastructure.gh.services.delivery_estimate import DeliveryEstimate
from vibey.infrastructure.gh.services.interfaces.work_history_calculator_interface import (
    WorkHistoryCalculatorInterface,
)
from vibey.infrastructure.gh.services.work_history import WorkHistory


class WorkHistoryCalculator(WorkHistoryCalculatorInterface, DeliveryHistoryCalculatorInterface):
    """Turns forge observations into the work statistics the calculus consumes."""

    def __init__(
        self, size_weights: Sequence[tuple[str, float]] = DeliveryEstimate.DEFAULT_SIZE_WEIGHTS
    ) -> None:
        weights = tuple((str(label).casefold(), float(value)) for label, value in size_weights)
        if not weights or any(value <= 0 or not math.isfinite(value) for _, value in weights):
            raise ValueError("size weights must contain positive finite values")
        self._weights = weights

    def calculate(self, snapshot: DeliverySourceSnapshotInterface) -> WorkHistory:
        issues = tuple(issue for issue in snapshot.issues if not issue.is_pull_request)
        open_issues = tuple(issue for issue in issues if issue.state.casefold() == "open")
        open_prs = tuple(pull for pull in snapshot.pull_requests if pull.state.casefold() == "open")
        merged = tuple(pull for pull in snapshot.pull_requests if pull.merged_at is not None)
        open_issue_units = sum(self._weight(issue.labels) for issue in open_issues)
        open_pr_units = sum(self._weight(pull.labels) for pull in open_prs)
        merged_units_by_day: dict[str, float] = {}
        for pull in merged:
            day = self._day(pull.merged_at)
            if day is not None:
                merged_units_by_day[day] = merged_units_by_day.get(day, 0.0) + self._weight(
                    pull.labels
                )
        commit_days = {
            day
            for commit in snapshot.commits
            if (day := self._day(commit.committed_at)) is not None
        }
        merge_rates = tuple(merged_units_by_day.values())
        commit_rates = (len(snapshot.commits) / len(commit_days)) if commit_days else None
        daily_commits = self._daily_commit_counts(snapshot)
        return WorkHistory(
            issue_count=len(issues),
            open_issue_count=len(open_issues),
            open_pull_request_count=len(open_prs),
            merged_pull_request_count=len(merged),
            commit_count=len(snapshot.commits),
            open_issue_units=round(open_issue_units, 6),
            open_pull_request_units=round(open_pr_units, 6),
            remaining_units=round(open_issue_units + open_pr_units, 6),
            completed_units=round(sum(self._weight(p.labels) for p in merged), 6),
            active_commit_days=len(commit_days),
            active_merge_days=len(merge_rates),
            mean_units_per_merge_day=self._mean(merge_rates),
            median_units_per_merge_day=self._median(merge_rates),
            mean_commits_per_active_day=commit_rates,
            median_commits_per_active_day=self._median(daily_commits),
        )

    def _weight(self, labels: Sequence[str]) -> float:
        normalized = {label.casefold().replace("size/", "") for label in labels}
        for label, value in self._weights:
            if label.replace("size/", "") in normalized:
                return value
        return next(
            (value for label, value in self._weights if label.replace("size/", "") == "s"),
            self._weights[0][1],
        )

    @staticmethod
    def _day(value: str | None) -> str | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value).date().isoformat()
        except ValueError:
            return None

    @staticmethod
    def _mean(values: Sequence[float]) -> float | None:
        return None if not values else sum(values) / len(values)

    @staticmethod
    def _median(values: Sequence[float]) -> float | None:
        if not values:
            return None
        ordered = sorted(values)
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2

    @classmethod
    def _daily_commit_counts(cls, snapshot: DeliverySourceSnapshotInterface) -> tuple[float, ...]:
        counts: dict[str, int] = {}
        for commit in snapshot.commits:
            day = cls._day(commit.committed_at)
            if day is not None:
                counts[day] = counts.get(day, 0) + 1
        return tuple(float(value) for value in counts.values())
