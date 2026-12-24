# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry


@dataclass(frozen=True, slots=True, kw_only=True)
class SurfaceDeadLetterRecord(SurfaceDeadLetterEntry):
    """A dead letter as it is read: the evidence, and whether a person has answered it."""

    id: UUID
    recorded_at: datetime
    answered_at: datetime | None
    answered_by: str | None
    requeue_request_id: str | None
