# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam over turning GitLab REST objects into the change-request facts the merge train reads.

Pure translation: no I/O, no clock, no state. `vibey.infrastructure.gh.models.forge.Forge.CHANGE_REQUEST_FACT_KEYS` names the
keys every translation answers with.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
    from vibey.infrastructure.gh.models.check_result import CheckResult


@runtime_checkable
class GitLabFactsInterface(Protocol):
    """Translates GitLab merge requests, commit statuses, approvals and notes."""

    def state(self, mr: Mapping[str, Any]) -> str:
        """`OPEN`, `CLOSED` or `MERGED` for a merge request."""
        ...

    def draft(self, mr: Mapping[str, Any]) -> bool:
        """Whether the merge request is a draft."""
        ...

    def rollup_entry(self, status: Mapping[str, Any]) -> dict[str, Any]:
        """One commit status as a `statusCheckRollup` entry."""
        ...

    def check_result(self, status: Mapping[str, Any], sha: str) -> CheckResult:
        """One commit status as a forge-neutral check result on `sha`."""
        ...

    def review_decision(self, approvals: Mapping[str, Any]) -> str:
        """`APPROVED` when the merge request is approved by a named approver, else empty."""
        ...

    def comment(self, note: Mapping[str, Any]) -> dict[str, Any]:
        """One note as the mapping the conversation readers expect."""
        ...

    def change_request(
        self,
        mr: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        approvals: Mapping[str, Any],
    ) -> dict[str, Any]:
        """The facts for `CHANGE_REQUEST_FACT_KEYS`; `changedFiles` only when the forge says."""
        ...

    def threaded(
        self,
        mr: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        approvals: Mapping[str, Any],
        notes: Sequence[Mapping[str, Any]],
        source_project: Mapping[str, Any],
    ) -> dict[str, Any]:
        """The facts for `THREADED_CHANGE_REQUEST_FACT_KEYS`; system notes are dropped."""
        ...

    def branch_request(self, raw: dict[str, Any]) -> ChangeRequest:
        """One open change request's number, branches, head commit, text and fork flag."""
        ...

    def issue(self, raw: dict[str, Any], notes: list[dict[str, Any]]) -> dict[str, Any]:
        """The facts for `ISSUE_FACT_KEYS`; system notes are dropped."""
        ...

    def review_comment(self, note: dict[str, Any], pull_request_url: str) -> dict[str, Any]:
        """The facts for `REVIEW_COMMENT_KEYS`; a note carries no diff hunk."""
        ...

    def thread_page(
        self, numbers: tuple[int, ...], discussions: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """The resolvable discussions of the first of `numbers`, as one GraphQL envelope page."""
        ...
