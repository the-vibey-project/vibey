# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The policy's answer to "may a lane start now", with the state to carry on (#1178)."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.eternity_hold import EternityHold
from vibey.domain.engine.models.eternity_state import EternityState


@dataclass(frozen=True)
class EternityDecision:
    state: EternityState
    # None when the lane may start.
    hold: EternityHold | None = None
    # Signals this look could not read, so nothing claims they were fine (10.f).
    unmeasured: tuple[str, ...] = ()
