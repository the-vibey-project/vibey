# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam over turning Forgejo REST objects into the change-request facts the merge train reads.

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
class ForgejoFactsInterface(Protocol):
    """Translates Forgejo pull requests, statuses, reviews and comments."""

    def state(self, raw: Mapping[str, Any]) -> str:
        """`OPEN`, `CLOSED` or `MERGED` for a pull request."""
        ...

    def draft(self, pull: Mapping[str, Any]) -> bool:
        """Whether the pull request is a draft, by its flag or a `WIP:` title."""
        ...

    def check_name(self, context: str) -> str:
        """A status context without the ` (<event>)` suffix Forgejo Actions appends."""
        ...

    def rollup_entry(self, status: Mapping[str, Any]) -> dict[str, Any]:
        """One commit status as a `statusCheckRollup` entry."""
        ...

    def check_result(self, status: Mapping[str, Any], sha: str) -> CheckResult:
        """One commit status as a forge-neutral check result on `sha`."""
        ...

    def review_decision(self, reviews: Sequence[Mapping[str, Any]]) -> str:
        """`APPROVED`, `CHANGES_REQUESTED` or empty, from each reviewer's latest review."""
        ...

    def comment(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        """One comment as the mapping the conversation readers expect."""
        ...

    def change_request(
        self,
        pull: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        reviews: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        """The facts for `CHANGE_REQUEST_FACT_KEYS`; `changedFiles` only when the forge says."""
        ...

    def threaded(
        self,
        pull: Mapping[str, Any],
        statuses: Sequence[Mapping[str, Any]],
        reviews: Sequence[Mapping[str, Any]],
        comments: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        """The facts for `THREADED_CHANGE_REQUEST_FACT_KEYS`."""
        ...

    def branch_request(self, raw: dict[str, Any]) -> ChangeRequest:
        """One open change request's number, branches, head commit, text and fork flag."""
        ...

    def issue(self, raw: dict[str, Any], comments: list[dict[str, Any]]) -> dict[str, Any]:
        """The facts for `ISSUE_FACT_KEYS`, plus `pull_request` when the issue is one."""
        ...

    def subject(self, raw: dict[str, Any], comments: list[dict[str, Any]]) -> dict[str, Any]:
        """The facts for `SUBJECT_FACT_KEYS`."""
        ...

    def review_comment(self, raw: dict[str, Any]) -> dict[str, Any]:
        """The facts for `REVIEW_COMMENT_KEYS`."""
        ...

    def thread_page(
        self, numbers: tuple[int, ...], comments: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """The review threads of the first of `numbers`, as one GraphQL envelope page."""
        ...
