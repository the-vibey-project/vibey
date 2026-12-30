# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class GateProgramsInterface(Protocol):
    def unresolved(self, programs: Sequence[str]) -> tuple[str, ...]:
        """Those of `programs` a gate command could not start, looked up where gates run.
        Empty when that place cannot be inspected, such as inside a container."""
        ...
