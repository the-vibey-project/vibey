# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Fitloop` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.observation import Observation


@runtime_checkable
class FitloopInterface(Protocol):
    @staticmethod
    def recorded_observations(journal: Path, model: str | None = ...) -> list[Observation]:
        """Measurements a previous run wrote, so constants carry across invocations."""
        ...
