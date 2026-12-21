# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `IssueTriage` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.ranked_issue import RankedIssue
    from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import (
        GhTransportInterface,
    )


@runtime_checkable
class IssueTriageInterface(Protocol):
    @staticmethod
    def classify(issue: dict[str, Any]) -> str:
        """Classify from explicit severity labels first, then conservative title signals."""
        ...

    @staticmethod
    def ensure_labels(transport: GhTransportInterface | None = ...) -> None: ...

    @staticmethod
    def fetch_open_issues(
        limit: int = ..., transport: GhTransportInterface | None = ...
    ) -> list[dict[str, Any]]: ...

    @staticmethod
    def rank(issue: dict[str, Any]) -> RankedIssue: ...

    @staticmethod
    def triage(
        issues: list[dict[str, Any]] | None = ..., transport: GhTransportInterface | None = ...
    ) -> list[RankedIssue]:
        """Reconcile every open issue and return the complete ordered list."""
        ...

    @staticmethod
    def set_bump(issue: int, bumped: bool, transport: GhTransportInterface | None = ...) -> None:
        """Explicitly promote or remove promotion, then leave ordinary triage to the sweep."""
        ...

    @staticmethod
    def summary(items: list[RankedIssue]) -> str: ...
