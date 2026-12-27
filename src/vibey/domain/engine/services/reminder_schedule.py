# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.domain.engine.services.interfaces.reminder_schedule_interface import (
    ReminderScheduleInterface,
)


@dataclass(frozen=True, slots=True)
class ReminderSchedule(ReminderScheduleInterface):
    """When a waiting gate is reminded about: first after `after_seconds`, then every
    `every_seconds`, at most `max_reminders` times (0: never)."""

    after_seconds: int = GateNotice.DEFAULT_REMIND_AFTER_SECONDS
    every_seconds: int = GateNotice.DEFAULT_REMIND_EVERY_SECONDS
    max_reminders: int = GateNotice.DEFAULT_MAX_REMINDERS

    def due(self, *, waited_seconds: float, recorded: frozenset[int], silent: bool) -> int | None:
        """The notice to send now, or None.

        A gate with no raise notice on record gets one first -- one raised before this
        release, or by a process that could not record it. Then the latest reminder the
        clock has reached, if it is past every one recorded: a sweep that was down for a
        week sends the one reminder now due, not the seven it missed. `silent` projects
        get no reminders; their raise notice already said nobody would hear them.
        """
        if GateNotice.RAISED_NOTICE not in recorded:
            return GateNotice.RAISED_NOTICE
        if silent or self.max_reminders == 0 or waited_seconds < self.after_seconds:
            return None
        reached = int((waited_seconds - self.after_seconds) // self.every_seconds) + 1
        number = min(self.max_reminders, reached)
        return number if number > max(recorded) else None
