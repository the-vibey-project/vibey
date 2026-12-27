# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Signals a whole process group."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class ProcessGroupKillerInterface(Protocol):
    def killpg(self, pid: int, sig: int) -> None: ...
