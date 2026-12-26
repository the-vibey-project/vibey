# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LatencyWindow` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LatencyWindowInterface(Protocol):
    @property
    def samples(self) -> tuple[float, ...]: ...

    @property
    def calls(self) -> int: ...

    @property
    def errors(self) -> int: ...

    @property
    def slowest(self) -> float: ...

    def add(self, seconds: float, *, failed: bool) -> None: ...
