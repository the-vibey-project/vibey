# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The path from an inbound message to the responder; interfaces declare, never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class MessagingInboxInterface(Protocol):
    @property
    def watermark(self) -> str | None:
        """Where the next poll starts: every message before it has been handled."""
        ...

    async def poll(self) -> int:
        """Handle what arrived since the watermark, and say how many replies were sent."""
        ...
