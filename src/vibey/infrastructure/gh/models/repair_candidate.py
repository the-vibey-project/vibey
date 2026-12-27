# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class RepairCandidate:
    """One coordinate in the repair ranking: its value, its material's exponent and
    `∂ln T/∂d`. The last two are `None` for a measured shortfall whose material earned no
    exponent."""

    coordinate: str
    value: float
    k: float | None
    derivative: float | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
