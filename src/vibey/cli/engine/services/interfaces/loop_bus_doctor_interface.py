# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `loop-bus` section of doctor. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopBusDoctorInterface(Protocol):
    """Reports the broker and both loops when the queue or the engines use the bus."""

    async def doctor_lines(self) -> tuple[list[str], bool]:
        """The section's lines and whether it passed; no lines when the bus is not in use."""
        ...
