# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


@dataclass(frozen=True)
class Machine:
    """The hardware side of the fit, as honestly as the machine states it."""

    total_gb: float
    free_gb: float
    swap_used_gb: float
    swap_total_gb: float
    # Whether this machine stated its own size at all. A machine that could not be read
    # reports zeros -- and zero is not a measurement, it is the absence of one. Without
    # this flag the two are indistinguishable, and an unreadable machine looks like a
    # machine with room for nothing, which is exactly the silent failure doctrine 10
    # forbids. `decide()` turns a false here into a loud FLOOR.
    readable: bool = True

    @property
    def available_gb(self) -> float:
        """What a model could actually occupy right now: free memory plus the
        paging space not already spoken for."""
        return round(self.free_gb + max(self.swap_total_gb - self.swap_used_gb, 0.0), 2)
