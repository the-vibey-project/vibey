# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `GitHubApprovals` (vibey ADR-0016). Every verb answers `(answer, problem)`."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GitHubApprovalsInterface(Protocol):
    """What the delegated approver reads from GitHub, and the one review it writes."""

    def variable(self, name: str, *, cwd: Path) -> tuple[Any, str]:
        """The Actions repository variable `name`."""
        ...

    def viewer(self, *, cwd: Path) -> tuple[Any, str]:
        """The account the calls are authenticated as."""
        ...

    def commits(self, number: int, *, cwd: Path) -> tuple[Any, str]:
        """A change request's commits and their authors."""
        ...

    def reviews(self, number: int, *, cwd: Path) -> tuple[Any, str]:
        """A change request's reviews."""
        ...

    def open_heads(self, *, limit: int, cwd: Path) -> tuple[Any, str]:
        """Up to `limit` open change requests with their head commits."""
        ...

    def approve(self, number: int, *, head: str, body: str, cwd: Path) -> tuple[Any, str]:
        """Submit one approving review pinned to `head`."""
        ...
