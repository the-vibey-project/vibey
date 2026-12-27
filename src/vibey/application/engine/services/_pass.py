# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field
from uuid import UUID

from vibey.application.engine.services.interfaces.pass_interface import PassInterface
from vibey.application.engine.services.queue_reap_report import QueueReapReport
from vibey.domain.engine.models.policy_outcome import PolicyOutcome
from vibey.domain.engine.services.reap_verdict import ReapVerdict


@dataclass(slots=True)
class _Pass(PassInterface):
    """What one pass has found so far, and which sources it read whole."""

    report: QueueReapReport
    project_of: dict[str, UUID] = field(default_factory=dict)
    """Each job-queue verdict's queue, to the project it is recorded under."""
    job_queue_read: bool = False
    broker_read: bool = False
    unmeasured: set[str] = field(default_factory=set)
    """Broker queues this pass could not judge whole: none of their sightings clear."""

    def add(
        self,
        *,
        acted: tuple[ReapVerdict, ...] = (),
        surfaced: tuple[ReapVerdict, ...] = (),
        cleared: tuple[ReapVerdict, ...] = (),
        policy: PolicyOutcome | None = None,
        notes: tuple[str, ...] = (),
        unreadable: tuple[str, ...] = (),
    ) -> None:
        self.report = self.report.joined(
            QueueReapReport(
                project_id=self.report.project_id,
                dry_run=self.report.dry_run,
                acted=acted,
                surfaced=surfaced,
                cleared=cleared,
                policy=policy,
                notes=notes,
                unreadable=unreadable,
            )
        )
