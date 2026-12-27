# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EngineSelection` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.models.selection_inputs import SelectionInputs
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EngineSelectionInterface(Protocol):
    @staticmethod
    def selection_inputs_for_job(
        job: JobRecord, *, pool: frozenset[EngineId] | None = ...
    ) -> SelectionInputs:
        """Pure derivation of what this job's engine selection must honor."""
        ...
