# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.estimate_interface import EstimateInterface

if TYPE_CHECKING:
    pass


@dataclass(frozen=True)
class Estimate(EstimateInterface):
    """The two constants, plus how much evidence stands behind them."""

    slots: float
    base_s: float
    rate_s_per_kb: float
    samples: int

    def service_s(self, payload_bytes: int) -> float:
        """τ for a payload of this size."""
        return round(self.base_s + self.rate_s_per_kb * (payload_bytes / 1024), 1)
