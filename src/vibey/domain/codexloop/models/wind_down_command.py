# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WindDownCommand:
    reason: str

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise ValueError("wind-down reason must be non-empty")

    def to_dict(self) -> dict[str, object]:
        return {"kind": "wind_down", "reason": self.reason}
