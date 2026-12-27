# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class AbandonmentReport:
    """What abandoning a project did -- or, for a dry run, would do.

    `project` is the row as it now stands; `left` is the phase it was in before, the same
    as `project.phase` when nothing moved. `jobs` are the unsettled jobs cancelled (or
    that would be), as they stood before; `gates` are the open gates withdrawn (or that
    would be), as they stood before. `written` is whether anything was written: never
    for a dry run, and never for a project already abandoned. `reason`, `by` and
    `account` are the attribution the abandonment is (or would be) recorded under.
    """

    project: ProjectRecord
    left: StoredPhase
    already_abandoned: bool
    written: bool
    jobs: tuple[JobRecord, ...] = ()
    gates: tuple[HumanGateRecord, ...] = ()
    reason: str | None = None
    by: str | None = None
    account: str | None = None
