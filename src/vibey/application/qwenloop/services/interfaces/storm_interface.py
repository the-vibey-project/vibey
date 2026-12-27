# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Storm` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.models.repo_item import RepoItem


@runtime_checkable
class StormInterface(Protocol):
    @staticmethod
    def build_plan(
        *,
        repo: str,
        issues: list[RepoItem] | None,
        pull_requests: list[RepoItem] | None,
        author: str,
        repository_context: str = ...,
        editing_rules: str = ...,
    ) -> str:
        """Build the qwenloop plan text for one repo's storm-mode run."""
        ...

    @staticmethod
    def build_item_plans(
        *,
        repo: str,
        issues: list[RepoItem] | None,
        pull_requests: list[RepoItem] | None,
        author: str,
        repository_context: str = ...,
        editing_rules: str = ...,
    ) -> list[Any]:
        """Split one live backlog into bounded plans, one issue or PR per model run."""
        ...
