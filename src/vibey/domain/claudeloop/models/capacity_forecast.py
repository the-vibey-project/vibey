# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.headroom import Headroom


@dataclass(frozen=True, slots=True)
class CapacityForecast:
    binding: Headroom
    dimensions: tuple[Headroom, ...]
    turns_until_exhaustion: float | None
    seconds_until_reset: float | None

    @property
    def known(self) -> bool:
        return self.binding.known
