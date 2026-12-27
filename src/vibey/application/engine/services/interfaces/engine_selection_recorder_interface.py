# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence

    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.models.selection_inputs import SelectionInputs
    from vibey.domain.engine.models.candidate import Candidate
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EngineSelectionRecorderInterface(Protocol):
    """The contract of `application/engine/services/engine_selection_recorder.py`."""

    async def record(
        self,
        job: JobRecord,
        inputs: SelectionInputs,
        winner: EngineId | None,
        candidates: Sequence[Candidate],
        *,
        outcome: str,
        detail: str | None,
    ) -> None:
        """Append one `EngineSelected` event for this selection."""
        ...
