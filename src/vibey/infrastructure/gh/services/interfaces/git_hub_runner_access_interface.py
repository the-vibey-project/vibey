# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `GitHubRunnerAccess` (vibey ADR-0016)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class GitHubRunnerAccessInterface(Protocol):
    """The two questions asked of GitHub with a runner's own credential."""

    def accepts(self, host: str, env: Mapping[str, str]) -> bool:
        """True when `host` accepts the login `env` selects."""
        ...

    def runners(
        self, host: str, repository: str, env: Mapping[str, str], *, query: str
    ) -> tuple[int, str]:
        """The runners registered with `repository`, filtered by `query`: status and output."""
        ...
