# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.domain.engine.models.candidate import Candidate

if TYPE_CHECKING:
    pass
from vibey.domain.engine.services.overflow_grounds import OverflowGrounds


@dataclass(frozen=True, slots=True)
class DispatchPlan:
    """The candidates SWRR may choose from. `overflow` is set only when they are paid
    engines taking the job because the local tier is saturated."""

    candidates: tuple[Candidate, ...]
    overflow: OverflowGrounds | None = None
