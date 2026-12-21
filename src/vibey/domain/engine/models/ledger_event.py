# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_provenance import UnrecognizedProvenance
from vibey.domain.engine.services.engine import StoredEngineId
from vibey.domain.engine.services.phase_support import StoredPhase

if TYPE_CHECKING:
    from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind

type LedgerEventKind = EventKind | UnrecognizedEventKind
type StoredProvenance = Provenance | UnrecognizedProvenance


@dataclass(frozen=True, slots=True)
class LedgerEvent:
    """One event as a reader sees it. Every closed vocabulary on it is read
    forward-compatibly -- `kind` since vibey#275, `phase`, `engine_id` and
    `provenance` since vibey#287 -- so an event a newer vibey wrote is kept whole,
    and a writer's draft (`LedgerEventDraft`) takes only members."""

    event_id: UUID
    project_id: UUID
    cycle: int
    phase: StoredPhase
    seq: int
    kind: LedgerEventKind
    engine_id: StoredEngineId | None
    job_id: UUID | None
    causation_id: UUID | None
    correlation_id: UUID
    provenance: StoredProvenance
    produced_at: datetime
    payload: Mapping[str, object]
    digest: str

    @property
    def interpretable(self) -> bool:
        """Semantic projections need a known phase and trust class. Accounting
        and lossless ledger export instead retain every event (vibey#287)."""
        return isinstance(self.phase, Phase) and isinstance(self.provenance, Provenance)
