# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind the PostgreSQL side of human gates (ADR-0009).

Mirrors `vibey/infrastructure/db/human_gate_repository.py` (ADR-0016). Interfaces
declare; they never consume. The DTO and draft types are imported under TYPE_CHECKING
only.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class GateAnsweredDraftBuilderInterface(Protocol):
    """Builds the `GateAnswered` ledger draft for one answered gate."""

    def build(
        self, project: ProjectRecord, gate: HumanGateRecord, *, account: str | None, at: datetime
    ) -> LedgerEventDraft:
        """Filed under the project's cycle and phase, `trusted`, with no engine and no
        job of its own. Raises `WrongPhase` for a phase this vibey does not know."""
        ...
