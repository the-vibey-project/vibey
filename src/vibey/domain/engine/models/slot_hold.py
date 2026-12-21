# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.services.overflow_grounds import OverflowGrounds


@dataclass(frozen=True, slots=True)
class SlotHold:
    """Hold the job in the queue for a local slot, and look again after `retry_after_seconds`.

    Only ever planned when overflow could follow -- a paid engine with a free slot exists
    and the cap allows one -- so a job is never held for something that cannot happen.
    """

    retry_after_seconds: int
    grounds: OverflowGrounds

    @property
    def detail(self) -> str:
        occupied = ", ".join(
            f"{o.engine_id.value} {o.in_flight}/{o.slots}" for o in self.grounds.local
        )
        return (
            f"held for a local slot ({occupied}); waited "
            f"{self.grounds.waited_seconds:.0f}s of {self.grounds.overflow_after_seconds}s "
            f"before a paid engine may take it as overflow "
            f"({self.grounds.cap_remaining} of {self.grounds.paid_daily_cap} left today)"
        )
