# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OverflowGrounds` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class OverflowGroundsInterface(Protocol):
    @property
    def cap_remaining(self) -> int:
        """Overflows still allowed today, before this one."""
        ...

    def payload(self) -> dict[str, object]: ...
