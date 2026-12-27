# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The control consumer seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ControlConsumerInterface(Protocol):
    """Routes a loop's control commands to its seat hosts (ADR-0046 §3)."""

    async def start(self) -> None:
        """Bind a private control queue and consume it."""
        ...

    async def stop(self) -> None:
        """Cancel the control consumer."""
        ...
