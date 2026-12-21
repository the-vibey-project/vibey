# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.infrastructure.gh.services.estimate import Estimate


@dataclass(frozen=True)
class Fit:
    verdict: str
    reason: str
    projected_wait_s: float
    projected_service_s: float
    headroom_gb: float
    estimate: Estimate | None = None
    notes: tuple[str, ...] = field(default=())

    @property
    def ok(self) -> bool:
        from vibey.infrastructure.gh.services.fit_support import FitSupport

        return self.verdict == FitSupport.ADMIT
