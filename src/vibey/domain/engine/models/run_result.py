# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.run_status import RunStatus


@dataclass(frozen=True, slots=True)
class RunResult:
    """What a run came to. It carries no completion, success or capacity field: an exit is
    reported as an exit, and whether the work is done is a claim only evidence can make."""

    run_id: UUID
    status: RunStatus
    exit_code: int | None
    meta_status: str | None
    started_at: datetime | None
    finished_at: datetime
    detail: str
    stdout: str | None
    stderr: str | None
    cached_at: datetime | None

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.run_protocol import RunProtocol

        RunProtocol._require_aware(
            "RunResult",
            started_at=self.started_at,
            finished_at=self.finished_at,
            cached_at=self.cached_at,
        )
