# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.services.engine_loop import EngineLoop


@dataclass(frozen=True, slots=True)
class LoopRoutedRecord:
    """What a route decision writes to the ledger (ADR-0046 §3): the route's measurements
    travel with it (decision D9), so the ledger and the loop's own measurement log agree on
    one set of numbers for the same route."""

    route_id: UUID
    loop_id: EngineLoop.LoopId
    engine_id: str
    seat: str
    model: str | None
    switched: bool
    reason: str
    route_ms: float
    seat_depth: int | None
    seat_oldest_wait_seconds: float | None

    def to_payload(self) -> dict[str, object]:
        return {
            "route_id": str(self.route_id),
            "loop_id": self.loop_id.value,
            "engine_id": self.engine_id,
            "seat": self.seat,
            "model": self.model,
            "switched": self.switched,
            "reason": self.reason,
            "route_ms": self.route_ms,
            "seat_depth": self.seat_depth,
            "seat_oldest_wait_seconds": self.seat_oldest_wait_seconds,
        }
