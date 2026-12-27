# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Starting a GitHub Actions workflow by name (#1577): part of the GitHub adapter."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from vibey.infrastructure.gh.services.interfaces.git_hub_workflow_dispatch_interface import (
    GitHubWorkflowDispatchInterface,
)


class GitHubWorkflowDispatch(GitHubWorkflowDispatchInterface):
    """Implements `GitHubWorkflowDispatchInterface` over an injected process runner."""

    def __init__(self, run: Callable[[Sequence[str], str | None], tuple[int, str]]) -> None:
        self._run = run

    def dispatch(self, workflow: str, *, cwd: str | None) -> tuple[int, str]:
        return self._run(("gh", "workflow", "run", workflow), cwd)
