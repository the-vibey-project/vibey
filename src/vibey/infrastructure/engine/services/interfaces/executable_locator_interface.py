# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a program is on this machine."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class ExecutableLocatorInterface(Protocol):
    def which(self, name: str) -> str | None: ...
