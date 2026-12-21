# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ChildEnvironmentInterface(Protocol):
    """Builds the environment one kind of child process starts with."""

    def build(self) -> dict[str, str]:
        """The environment, read from the source at call time: allow-listed names only,
        vibey's Python environment stripped, the caller's overlay laid over it last."""
        ...
