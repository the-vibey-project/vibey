# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What ETERNITY remembers between lanes on one worker (#1178)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EternityState:
    # The duty cycle in force; None until first judged, then the envelope's target or less.
    duty: float | None = None
    # No lane starts before this instant of the caller's clock.
    rest_until: float = 0.0
    # Consecutive looks that found the host strained.
    strain: int = 0
    swapouts: int | None = None
    swapouts_at: float = 0.0
