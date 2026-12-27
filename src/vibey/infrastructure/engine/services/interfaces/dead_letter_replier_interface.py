# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The dead letter replier seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DeadLetterReplierInterface(Protocol):
    """Answers a loop's dead letters terminally (ADR-0046 §3)."""

    async def start(self) -> None:
        """Consume the intake's and every seat's dead queue."""
        ...

    async def stop(self) -> None:
        """Cancel every dead-letter consumer."""
        ...
