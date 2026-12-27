# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.capacity_forecast import CapacityForecast


@dataclass(frozen=True, slots=True)
class WindDownAndFinish:
    """Stop cleanly *before* capacity runs out, so the handoff artifacts can
    still be produced with room to spare.

    Distinct from Finish: the work is not done and not blocked, it is being
    handed over. A supervisor reads this as "resume me elsewhere", not "this
    failed".
    """

    reason: str
    forecast: CapacityForecast
