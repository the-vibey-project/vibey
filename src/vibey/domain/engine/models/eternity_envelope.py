# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What ETERNITY keeps the host inside (#1178). Every figure is declared, none is assumed."""

from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class EternityEnvelope:
    """The sustainable envelope of one host. Defaults aim at about 80% of what it can do."""

    duty_cycle: float = 0.8
    duty_floor: float = 0.3
    duty_step: float = 0.1
    free_memory_floor: float = 0.2
    thermal_floor: float = 1.0
    load_ceiling: float = 0.8
    swapout_pages_per_minute: float = 1000.0
    # The shortest span a swap rate is taken over, so one page is not read as a storm.
    swap_window_seconds: float = 10.0
    recovery_margin: float = 0.05
    backoff_seconds: float = 60.0
    max_backoff_seconds: float = 900.0
    require_ac: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.require_ac, bool):
            raise ValueError("eternity require_ac must be true or false")
        for field in fields(self):
            if field.name == "require_ac":
                continue
            value = getattr(self, field.name)
            if isinstance(value, bool) or not isinstance(value, int | float) or value < 0:
                raise ValueError(f"eternity {field.name} must be a number of at least 0")
        for name in ("duty_cycle", "duty_floor"):
            if not 0 < getattr(self, name) <= 1:
                raise ValueError(f"eternity {name} must be above 0 and at most 1")
        if self.duty_floor > self.duty_cycle:
            raise ValueError("eternity duty_floor must not exceed duty_cycle")
        for name in ("free_memory_floor", "thermal_floor"):
            if getattr(self, name) > 1:
                raise ValueError(f"eternity {name} must be at most 1")
        if self.max_backoff_seconds < self.backoff_seconds:
            raise ValueError("eternity max_backoff_seconds must be at least backoff_seconds")
