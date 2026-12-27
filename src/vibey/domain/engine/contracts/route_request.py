# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_candidate import RouteCandidate


@dataclass(frozen=True, slots=True)
class RouteRequest:
    route_id: UUID
    loop_id: Loop
    project_id: UUID | None
    candidates: tuple[RouteCandidate, ...]
    pin: str | None
    model_pin: str | None
    min_context: int | None
    requested_at: datetime
    caller: str

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.run_protocol import RunProtocol

        seen: set[str] = set()
        for candidate in self.candidates:
            if candidate.engine_id in seen:
                raise ValueError(f"RouteRequest.candidates repeats engine {candidate.engine_id}")
            seen.add(candidate.engine_id)
        if self.min_context is not None and self.min_context < 1:
            raise ValueError(f"RouteRequest.min_context must be at least 1, got {self.min_context}")
        RunProtocol._require_aware("RouteRequest", requested_at=self.requested_at)
        if not self.caller:
            raise ValueError("RouteRequest.caller must not be empty")
