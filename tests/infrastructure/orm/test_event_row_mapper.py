# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One `event` row maps the same whether asyncpg or SQLAlchemy read it (no database)."""

from datetime import UTC, datetime
from uuid import uuid4

from vibey.domain.engine.models.unrecognized_event_kind import UnrecognizedEventKind
from vibey.infrastructure.engine.models.event_row_mapper import EventRowMapper

ROW: dict[str, object] = {
    "event_id": uuid4(),
    "project_id": uuid4(),
    "cycle": 1,
    "phase": "build",
    "seq": 1,
    "kind": "TurnRequested",
    "engine_id": None,
    "job_id": None,
    "causation_id": None,
    "correlation_id": uuid4(),
    "provenance": "agent",
    "produced_at": datetime(2026, 1, 1, tzinfo=UTC),
    "payload": {"a": 1},
    "digest": "d",
}


def test_a_decoded_row_and_a_text_row_map_to_the_same_event() -> None:
    mapper = EventRowMapper()

    decoded = mapper.to_event(ROW)

    assert decoded == mapper.to_event({**ROW, "payload": '{"a": 1}'})
    assert decoded.payload == {"a": 1}


def test_an_unknown_kind_still_reads_back() -> None:
    event = EventRowMapper().to_event({**ROW, "kind": "FutureKindX"})

    assert isinstance(event.kind, UnrecognizedEventKind)
