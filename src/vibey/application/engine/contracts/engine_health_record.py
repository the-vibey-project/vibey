# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.services.circuit import StoredCircuitState
from vibey.domain.engine.services.engine import StoredEngineId


@dataclass(frozen=True, slots=True)
class EngineHealthRecord:
    """One engine's health row. `engine_id` is read forward-compatibly
    (vibey#287): a row a newer vibey wrote for an engine this one does not know
    comes back under its stored id, is shown to the operator, and is never selected
    or written."""

    project_id: UUID
    engine_id: StoredEngineId
    installed: bool
    version: str | None
    conformance_ok: bool
    conformance_at: datetime | None
    auth_ok_at: datetime | None
    circuit: StoredCircuitState
    capacity_state: str | None
    resets_at: datetime | None
    probe_next_at: datetime | None
    probe_attempt: int
    consecutive_fail: int
    ewma_failure: float
    cost_usd_cycle: float
    selected_count: int
    # What the last failed login check said; None once one passes.
    auth_detail: str | None = None
