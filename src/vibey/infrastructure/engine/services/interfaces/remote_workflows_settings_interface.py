# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RemoteWorkflowsSettingsInterface(Protocol):
    """Where `vibey -w` sends a command, and how long it waits."""

    repository: str
    workflow: str
    ref: str
    poll_seconds: float
    timeout_seconds: float

    def repo_args(self) -> tuple[str, ...]:
        """`--repo OWNER/NAME` when one is declared; else nothing, and `gh` reads the
        repository from the working directory's git remote."""
        ...
