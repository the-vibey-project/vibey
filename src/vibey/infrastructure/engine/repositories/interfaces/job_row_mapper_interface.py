# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobRowMapper` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.job_state import JobState
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState
    from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase


@runtime_checkable
class JobRowMapperInterface(Protocol):
    def state(self, raw: str) -> JobState | UnrecognizedJobState: ...

    def phase(self, raw: str) -> Phase | UnrecognizedPhase: ...

    def to_record(self, row: Any) -> JobRecord: ...
