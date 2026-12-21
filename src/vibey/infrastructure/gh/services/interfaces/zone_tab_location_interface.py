# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ZoneTabLocation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
        ResolvedLocationInterface,
    )


@runtime_checkable
class ZoneTabLocationInterface(Protocol):
    @classmethod
    def parse(cls, coordinates: str) -> tuple[float, float] | None:
        """ISO 6709 `+DDMM[SS]+DDDMM[SS]` as decimal degrees."""
        ...

    def locate(self) -> ResolvedLocationInterface | None: ...
