# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance


@dataclass(frozen=True, slots=True)
class LedgerEventDraft:
    """Everything a LedgerEvent needs except event_id, seq, and the range
    the digest folds over -- those are minted by the ledger appender."""

    project_id: UUID
    cycle: int
    phase: Phase
    kind: EventKind
    engine_id: EngineId | None
    job_id: UUID | None
    causation_id: UUID | None
    correlation_id: UUID
    provenance: Provenance
    produced_at: datetime
    payload: dict[str, object]
    digest: str
