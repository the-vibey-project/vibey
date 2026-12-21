# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import StoredJobState
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class DashboardState:
    project_id: UUID
    project_name: str
    repo_path: Path
    phase: StoredPhase
    cycle: int
    max_cycles: int
    visual_decision: str | None
    deployment_decision: str | None
    queue_depth: Mapping[StoredJobState, int]
    circuits: tuple[EngineHealthRecord, ...]
    active_worktrees: tuple[str, ...]
    ledger_tail: tuple[LedgerEvent, ...]

    @property
    def phase_label(self) -> str:
        """The phase as the operator reads it: a member's name, or the stored text
        of a phase a newer vibey wrote (vibey#287)."""
        return self.phase.name if isinstance(self.phase, Phase) else self.phase.value
