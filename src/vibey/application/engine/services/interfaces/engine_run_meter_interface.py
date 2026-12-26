# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EngineRunMeter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_event import EngineEvent
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.services.interfaces.run_outcome_interface import (
        RunOutcomeInterface,
    )
    from vibey.domain.engine.models.measurement import Measurement


@runtime_checkable
class EngineRunMeterInterface(Protocol):
    def observe(self, event: EngineEvent) -> None:
        """Add one engine event to the run's totals."""
        ...

    def measurements(
        self,
        *,
        outcome: RunOutcomeInterface,
        job: JobRecord,
        run_id: UUID,
        ended_at: datetime,
        ids: Callable[[], UUID] = ...,
    ) -> tuple[Measurement, ...]:
        """What the finished run measured: the loop, and the model when one was named."""
        ...
