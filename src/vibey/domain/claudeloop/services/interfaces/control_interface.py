# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Control` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ControlInterface(Protocol):
    @staticmethod
    def stop_outranks(commands: list[Any]) -> list[Any]:
        """Normalize a poll batch: if any Stop is present, only Stop remains."""
        ...
