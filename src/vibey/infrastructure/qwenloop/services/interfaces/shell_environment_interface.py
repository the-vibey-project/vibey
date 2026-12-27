# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the tools a run's model may call, confined to one worktree."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ShellEnvironmentInterface(Protocol):
    """What a model-chosen shell command may see: an allow-list, never a copy."""

    def admits(self, name: str) -> bool:
        """Whether `name` may reach the command: allowed, and not forbidden."""
        ...

    def build(self) -> dict[str, str]:
        """The allow-listed environment, read from the source at call time."""
        ...
