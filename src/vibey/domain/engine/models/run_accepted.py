# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.loop import Loop


@dataclass(frozen=True, slots=True)
class RunAccepted:
    run_id: UUID
    loop_id: Loop
    engine_id: str
    seat: str
    model: str | None
    instance: str
    pid: int | None
    started_at: datetime
    queued_seconds: float

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.run_protocol import RunProtocol

        RunProtocol._require_aware("RunAccepted", started_at=self.started_at)
        if self.queued_seconds < 0:
            raise ValueError(
                f"RunAccepted.queued_seconds must be at least 0, got {self.queued_seconds}"
            )
