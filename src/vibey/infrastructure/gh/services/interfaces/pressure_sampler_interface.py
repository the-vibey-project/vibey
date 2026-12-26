# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.pressure_reading import PressureReading


@runtime_checkable
class PressureSamplerInterface(Protocol):
    """Reads how hard this machine is working (#134; 9.b)."""

    def sample(self) -> PressureReading:
        """One reading. A field the machine will not state is `None`, never a guess."""
        ...
