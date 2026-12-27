# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DesignSpec` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DesignSpecInterface(Protocol):
    def is_buildable(self) -> tuple[str, ...]:
        """Returns violations; empty means the DESIGN -> BUILD guard can pass."""
        ...

    def hard_constraints(self) -> tuple[str, ...]: ...
