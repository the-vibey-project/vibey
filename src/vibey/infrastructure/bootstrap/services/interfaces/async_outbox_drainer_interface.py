# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AsyncOutboxDrainer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AsyncOutboxDrainerInterface(Protocol):
    async def drain(self, limit: int, *, max_attempts: int = ...) -> int:
        """Claim and send one batch; how many were sent."""
        ...
