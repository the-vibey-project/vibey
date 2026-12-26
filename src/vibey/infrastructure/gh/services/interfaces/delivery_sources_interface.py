# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeliverySources` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.issue_observation import IssueObservation
    from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation


@runtime_checkable
class DeliverySourcesInterface(Protocol):
    """Turns rows in `gh`'s shape into the observations the forecast reads."""

    def issues(self, value: list[Any]) -> tuple[IssueObservation, ...]:
        """The issues among `value`'s rows; a row with no number is left out."""
        ...

    def pull_requests(self, value: list[Any]) -> tuple[PullRequestObservation, ...]:
        """The change requests among `value`'s rows; a row with no number is left out."""
        ...
