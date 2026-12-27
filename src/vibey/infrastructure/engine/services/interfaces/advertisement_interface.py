# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind advertising the hub as `_vibey._tcp`.

Mirrors `vibey/infrastructure/hub/mdns.py` (ADR-0016). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AdvertisementInterface(Protocol):
    """A running advertisement."""

    async def close(self) -> None:
        """Withdraws the advertisement."""
        ...
