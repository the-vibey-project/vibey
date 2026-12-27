# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `GitHubDiscussions` (vibey ADR-0016). Every verb answers `(value, problem)`."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GitHubDiscussionsInterface(Protocol):
    """One repository's discussions: read a thread, write a comment, edit one."""

    def subject(self, number: int) -> tuple[dict[str, Any] | None, str]:
        """Discussion `number` as a conversation thread, whole or not at all."""
        ...

    def add_comment(self, discussion_id: str, body: str) -> tuple[str, str]:
        """Post a comment on a discussion: the forge's id for it."""
        ...

    def update_comment(self, node_id: str, body: str) -> tuple[bool, str]:
        """Replace the body of a discussion comment."""
        ...
