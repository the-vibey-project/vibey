# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What GitHub says to a self-hosted runner's own login (#1577): part of the GitHub adapter.

The caller supplies the environment, so the credential under question is always the runner's
own; only exit statuses and standard output are ever read back.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from vibey.infrastructure.gh.services.interfaces.git_hub_runner_access_interface import (
    GitHubRunnerAccessInterface,
)


class GitHubRunnerAccess(GitHubRunnerAccessInterface):
    """Implements `GitHubRunnerAccessInterface` over injected process runners."""

    def __init__(
        self,
        *,
        status: Callable[[tuple[str, ...], dict[str, str]], int],
        read: Callable[[tuple[str, ...], dict[str, str]], tuple[int, str]],
    ) -> None:
        self._status = status
        self._read = read

    def accepts(self, host: str, env: Mapping[str, str]) -> bool:
        return self._status(("gh", "auth", "status", "--hostname", host), dict(env)) == 0

    def runners(
        self, host: str, repository: str, env: Mapping[str, str], *, query: str
    ) -> tuple[int, str]:
        argv = (
            "gh",
            "api",
            "--hostname",
            host,
            "--paginate",
            f"repos/{repository}/actions/runners",
            "--jq",
            query,
        )
        return self._read(argv, dict(env))
