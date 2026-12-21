# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime, timedelta

from vibey.domain.engine.models.failover_record import FailoverRecord
from vibey.domain.engine.services.interfaces.failover_status_interface import (
    FailoverStatusInterface,
)


@dataclass(frozen=True, slots=True)
class FailoverStatus(FailoverStatusInterface):
    active: bool
    failover: FailoverRecord | None
    probe_ok: FailoverRecord | None
    """The first successful probe recorded after the latest failover, if any."""
    last_probe: FailoverRecord | None = None
    """The latest probe recorded after the latest failover, successful or not."""

    def probe_due(self, now: datetime, *, interval: timedelta | None = None) -> bool:
        """A probe may run: a failover is active and its scheduled time has come.

        With an `interval`, a probe already recorded after the failover -- one that failed --
        postpones the next by that long, so a caller that asks on every claim probes at most
        once per interval. Without one, only the failover's own schedule counts (the driver's
        timer is its own interval).
        """
        if not self.active or self.failover is None:
            return False
        if interval is not None and self.last_probe is not None:
            return now >= self.last_probe.at + interval
        not_before = self.failover.payload.get("probe_not_before")
        if not isinstance(not_before, str):
            return True
        return now >= datetime.fromisoformat(not_before)

    @property
    def may_hand_back(self) -> bool:
        return self.active and self.probe_ok is not None
