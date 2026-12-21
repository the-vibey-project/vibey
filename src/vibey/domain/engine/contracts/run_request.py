# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_supersede import RunSupersede


@dataclass(frozen=True, slots=True)
class RunRequest:
    run_id: UUID
    loop_id: Loop
    engine_id: str
    route_id: UUID | None
    model_pin: str | None
    purpose: RunPurpose
    args: tuple[str, ...]
    cwd: str
    run_dir: str | None
    supersedes: RunSupersede | None
    deadline_seconds: int
    start_by: datetime
    capture_output: bool
    requested_at: datetime
    caller: str

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.run_protocol import RunProtocol

        if not self.cwd.startswith("/"):
            raise ValueError(f"RunRequest.cwd must be absolute, got {self.cwd!r}")
        if self.deadline_seconds < 1:
            raise ValueError(
                f"RunRequest.deadline_seconds must be at least 1, got {self.deadline_seconds}"
            )
        RunProtocol._require_aware(
            "RunRequest", start_by=self.start_by, requested_at=self.requested_at
        )
