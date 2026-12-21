# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.capacity_forecast import CapacityForecast


@dataclass(frozen=True, slots=True)
class WindDown:
    reason: str
    forecast: CapacityForecast
