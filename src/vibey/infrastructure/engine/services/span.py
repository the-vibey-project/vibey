# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from vibey.infrastructure.engine.services.interfaces.span_interface import SpanInterface


@dataclass(slots=True)
class Span(SpanInterface):
    span_id: str
    name: str
    parent_id: str | None = None
    start_time: datetime = field(default_factory=lambda: datetime.now(UTC))
    end_time: datetime | None = None
    attributes: dict[str, object] = field(default_factory=dict)
    events: list[dict[str, object]] = field(default_factory=list)
    status: str = "OK"

    @property
    def duration(self) -> timedelta:
        if self.end_time is None:
            return datetime.now(UTC) - self.start_time
        return self.end_time - self.start_time

    def set_attribute(self, key: str, value: object) -> None:
        self.attributes[key] = value

    def add_event(self, name: str, attributes: dict[str, object] | None = None) -> None:
        self.events.append(
            {
                "name": name,
                "timestamp": datetime.now(UTC).isoformat(),
                "attributes": attributes or {},
            }
        )

    def finish(self, status: str = "OK") -> None:
        self.status = status
        self.end_time = datetime.now(UTC)
