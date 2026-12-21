# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.commit_observation import CommitObservation
    from vibey.infrastructure.gh.models.issue_observation import IssueObservation
    from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation


@runtime_checkable
class DeliverySourceSnapshotInterface(Protocol):
    @property
    def issues(self) -> tuple[IssueObservation, ...]: ...

    @property
    def pull_requests(self) -> tuple[PullRequestObservation, ...]: ...

    @property
    def commits(self) -> tuple[CommitObservation, ...]: ...

    @property
    def source_revision(self) -> str: ...

    @property
    def fingerprint(self) -> str: ...

    @property
    def problems(self) -> tuple[str, ...]: ...
