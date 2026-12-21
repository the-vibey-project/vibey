# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SystemdParallelism` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SystemdParallelismInterface(Protocol):
    @staticmethod
    def drop_in(parallel: int) -> str: ...

    def current(self) -> int | None: ...

    def apply(self, parallel: int) -> None: ...
