# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True, slots=True)
class WaitPolicyConfig:
    credits_probe_interval: timedelta = timedelta(seconds=120)
    credits_probe_ceiling: timedelta = timedelta(seconds=600)
    credits_backoff_factor: float = 1.5
    window_probe_interval: timedelta = timedelta(seconds=600)
    reset_grace: timedelta = timedelta(seconds=60)
    max_wait: timedelta | None = None

    def __post_init__(self) -> None:
        if self.credits_probe_interval <= timedelta(0):
            raise ValueError("credits_probe_interval must be positive")
        if self.credits_probe_ceiling < self.credits_probe_interval:
            raise ValueError("credits_probe_ceiling must be >= credits_probe_interval")
        if self.credits_backoff_factor < 1.0:
            raise ValueError("credits_backoff_factor must be >= 1.0")
        if self.window_probe_interval <= timedelta(0):
            raise ValueError("window_probe_interval must be positive")
