# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam of `GitHubWorkflowDispatch` (vibey ADR-0016)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class GitHubWorkflowDispatchInterface(Protocol):
    """Starts one workflow run."""

    def dispatch(self, workflow: str, *, cwd: str | None) -> tuple[int, str]:
        """Start `workflow`; the exit status and the output."""
        ...
