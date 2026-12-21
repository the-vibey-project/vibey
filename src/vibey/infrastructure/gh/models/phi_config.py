# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class PhiConfig:
    """Configurable dilation constants; the paper leaves ``phi`` empirical."""

    floor: float = 0.1
    epsilon: float = 0.01
    exponent: float = 1.0
    unknown_factor: float = 1.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.floor < 1.0:
            raise ValueError("phi floor must be at least 0 and below 1")
        if self.epsilon <= 0 or not math.isfinite(self.epsilon):
            raise ValueError("phi epsilon must be positive and finite")
        if self.exponent <= 0 or not math.isfinite(self.exponent):
            raise ValueError("phi exponent must be positive and finite")
        if self.unknown_factor < 1.0 or not math.isfinite(self.unknown_factor):
            raise ValueError("unknown phi factor must be finite and at least 1")
