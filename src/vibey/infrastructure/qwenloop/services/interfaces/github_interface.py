# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Github` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.repo_item import RepoItem


@runtime_checkable
class GithubInterface(Protocol):
    @staticmethod
    def list_repo_names(owner: str) -> list[str] | None:
        """Non-archived, non-fork repo names `gh` reports under `owner`; None if the call failed."""
        ...

    @staticmethod
    def list_open_issues(owner: str, repo: str) -> list[RepoItem] | None:
        """Open issues on `owner/repo`; None if the call failed (including issues disabled)."""
        ...

    @staticmethod
    def list_open_pull_requests(owner: str, repo: str) -> list[RepoItem] | None:
        """Open pull requests on `owner/repo`; None if the call failed."""
        ...
