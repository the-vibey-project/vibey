# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_status import RouteStatus


@dataclass(frozen=True, slots=True)
class RunRouted:
    route_id: UUID
    loop_id: Loop
    status: RouteStatus
    engine_id: str | None
    seat: str | None
    model: str | None
    switched: bool
    reason: str
    routed_at: datetime
    route_ms: float
    seat_depth: int | None
    seat_oldest_wait_seconds: float | None

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.run_protocol import RunProtocol

        named = self.engine_id is not None and self.seat is not None
        if named != (self.status is RouteStatus.ROUTED):
            raise ValueError(
                "RunRouted.engine_id and RunRouted.seat are both set exactly when status is "
                f"routed (status={self.status}, engine_id={self.engine_id!r}, seat={self.seat!r})"
            )
        RunProtocol._require_aware("RunRouted", routed_at=self.routed_at)
        if self.route_ms < 0:
            raise ValueError(f"RunRouted.route_ms must be at least 0, got {self.route_ms}")
