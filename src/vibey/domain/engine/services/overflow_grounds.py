# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.models.slot_occupancy import SlotOccupancy
from vibey.domain.engine.services.interfaces.overflow_grounds_interface import (
    OverflowGroundsInterface,
)


@dataclass(frozen=True, slots=True)
class OverflowGrounds(OverflowGroundsInterface):
    """Why a job may not have a local slot now, and what the cap allows -- the body of
    both the hold and the overflow records, so each states its own evidence (10.f)."""

    local: tuple[SlotOccupancy, ...]
    waited_seconds: float
    overflow_after_seconds: int
    paid_daily_cap: int
    paid_overflow_today: int

    @property
    def cap_remaining(self) -> int:
        """Overflows still allowed today, before this one."""
        return max(self.paid_daily_cap - self.paid_overflow_today, 0)

    def payload(self) -> dict[str, object]:
        return {
            "reason": "every eligible local slot is occupied",
            "local_slots": [
                {"engine": o.engine_id.value, "in_flight": o.in_flight, "slots": o.slots}
                for o in self.local
            ],
            "waited_seconds": round(self.waited_seconds, 3),
            "overflow_after_seconds": self.overflow_after_seconds,
            "paid_daily_cap": self.paid_daily_cap,
            "paid_overflow_today": self.paid_overflow_today,
            "cap_remaining": self.cap_remaining,
        }
