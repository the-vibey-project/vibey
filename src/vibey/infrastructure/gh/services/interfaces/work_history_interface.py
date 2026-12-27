# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class WorkHistoryInterface(Protocol):
    @property
    def issue_count(self) -> int: ...

    @property
    def open_issue_count(self) -> int: ...

    @property
    def open_pull_request_count(self) -> int: ...

    @property
    def merged_pull_request_count(self) -> int: ...

    @property
    def commit_count(self) -> int: ...

    @property
    def open_issue_units(self) -> float: ...

    @property
    def open_pull_request_units(self) -> float: ...

    @property
    def remaining_units(self) -> float: ...

    @property
    def completed_units(self) -> float: ...

    @property
    def active_commit_days(self) -> int: ...

    @property
    def active_merge_days(self) -> int: ...

    @property
    def mean_units_per_merge_day(self) -> float | None: ...

    @property
    def median_units_per_merge_day(self) -> float | None: ...

    @property
    def mean_commits_per_active_day(self) -> float | None: ...

    @property
    def median_commits_per_active_day(self) -> float | None: ...

    def as_dict(self) -> dict[str, object]: ...
