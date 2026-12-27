# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.surface_name import SurfaceName


@dataclass(frozen=True, slots=True)
class SurfaceDeadLetter:
    """A request that was set aside for a person, with why."""

    surface: SurfaceName
    operation: str
    op_id: str
    request_id: str
    reason: DeadLetterReason
    detail: str
    attempts: int
    delivery_count: int
    instance: str
    dead_lettered_at: datetime
    request: Mapping[str, object]
    retained: bool

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        SurfaceProtocol._require_detail(self.detail)
        SurfaceProtocol._require_aware("dead_lettered_at", self.dead_lettered_at)
        if self.attempts < 0:
            raise ValueError("attempts must be at least 0")
        if self.delivery_count < 0:
            raise ValueError("delivery_count must be at least 0")

    @property
    def message_id(self) -> str:
        """The AMQP message id: one dead letter per request and reason (ADR-0047 section 5)."""
        return f"{self.request_id}:{self.reason.value}"
