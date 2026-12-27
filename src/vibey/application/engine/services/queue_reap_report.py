# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.application.engine.services.interfaces.queue_reap_report_interface import (
    QueueReapReportInterface,
)
from vibey.domain.engine.models.policy_outcome import PolicyOutcome
from vibey.domain.engine.services.reap_verdict import ReapVerdict


@dataclass(frozen=True, slots=True)
class QueueReapReport(QueueReapReportInterface):
    """What one reaper pass measured and did (ADR-0056).

    ``acted`` holds the reaps the pass performed and recorded, or -- in a dry run -- the
    reaps it would have performed. ``surfaced`` holds the stuck conditions that move
    nothing. ``unreadable`` names every source the pass could not read: nothing is
    concluded from those, and a pass with any of them is not ``ok`` (10.f, 12.e).
    """

    project_id: UUID
    dry_run: bool
    acted: tuple[ReapVerdict, ...] = ()
    surfaced: tuple[ReapVerdict, ...] = ()
    policy: PolicyOutcome | None = None
    cleared: tuple[ReapVerdict, ...] = ()
    """Sightings recorded open earlier that this pass, reading their source whole, no
    longer found -- each closed on the ledger (#1108 review finding 4)."""
    notes: tuple[str, ...] = ()
    unreadable: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        """Every source was read, and the broker policy -- where one was reconciled -- was
        read back as written."""
        return not self.unreadable and (self.policy is None or self.policy.verified)

    def joined(self, other: "QueueReapReport") -> "QueueReapReport":
        """This part of a pass followed by `other`: every finding of both, in order."""
        return QueueReapReport(
            project_id=self.project_id,
            dry_run=self.dry_run,
            acted=self.acted + other.acted,
            surfaced=self.surfaced + other.surfaced,
            policy=other.policy if other.policy is not None else self.policy,
            cleared=self.cleared + other.cleared,
            notes=self.notes + other.notes,
            unreadable=self.unreadable + other.unreadable,
        )
