# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.machine import Machine


@runtime_checkable
class FreeFractionInterface(Protocol):
    """The share of a machine's memory a new process could get."""

    def of(self, machine: Machine) -> float | None:
        """Free over total, 0.0 to 1.0, or `None` when the machine would not state its size."""
        ...
