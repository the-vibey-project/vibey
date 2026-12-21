# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.work_history_interface import WorkHistoryInterface

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class WorkHistory(WorkHistoryInterface):
    issue_count: int
    open_issue_count: int
    open_pull_request_count: int
    merged_pull_request_count: int
    commit_count: int
    open_issue_units: float
    open_pull_request_units: float
    remaining_units: float
    completed_units: float
    active_commit_days: int
    active_merge_days: int
    mean_units_per_merge_day: float | None
    median_units_per_merge_day: float | None
    mean_commits_per_active_day: float | None
    median_commits_per_active_day: float | None

    def as_dict(self) -> dict[str, object]:
        return {
            "issues": {
                "total": self.issue_count,
                "open": self.open_issue_count,
                "open_units": self.open_issue_units,
            },
            "pull_requests": {
                "open": self.open_pull_request_count,
                "merged": self.merged_pull_request_count,
                "open_units": self.open_pull_request_units,
            },
            "commits": {
                "total": self.commit_count,
                "active_days": self.active_commit_days,
                "mean_per_active_day": self.mean_commits_per_active_day,
                "median_per_active_day": self.median_commits_per_active_day,
            },
            "work_units": {
                "remaining": self.remaining_units,
                "completed": self.completed_units,
            },
            "throughput": {
                "active_merge_days": self.active_merge_days,
                "mean_units_per_merge_day": self.mean_units_per_merge_day,
                "median_units_per_merge_day": self.median_units_per_merge_day,
            },
        }
