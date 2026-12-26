# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A `handoff` row reads the same from asyncpg and from the ORM seam (#600; no database)."""

from uuid import uuid4

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.infrastructure.engine.repositories.handoff_row_mapper import HandoffRowMapper
from vibey.infrastructure.engine.repositories.interfaces.handoff_row_mapper_interface import (
    HandoffRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.postgres_handoff_repository import (
    PostgresHandoffRepository,
)

COLUMNS = (
    "handoff_id",
    "project_id",
    "cycle",
    "phase",
    "from_engine",
    "to_engine",
    "reason",
    "from_seq",
    "to_seq",
    "range_digest",
    "envelope",
    "gate_mode",
    "gate_attempts",
    "gate_violations",
    "accepted",
)


def row(**changed: object) -> dict[str, object]:
    base: dict[str, object] = {name: name for name in COLUMNS}
    base |= {"envelope": {"a": 1}, "gate_violations": [{"rule": "r"}], "job_id": uuid4()}
    return base | changed


def test_text_and_decoded_json_rows_map_the_same() -> None:
    mapper = HandoffRowMapper()
    assert isinstance(mapper, HandoffRowMapperInterface)

    decoded = mapper.read(row())
    text = mapper.read(row(envelope='{"a": 1}', gate_violations='[{"rule": "r"}]'))

    assert decoded == text
    assert tuple(decoded) == COLUMNS


async def test_the_repository_reads_through_the_seam() -> None:
    repo = PostgresHandoffRepository(FakeOrm(FakeResult([row()]), FakeResult()))

    found = await repo.get(uuid4())

    assert found is not None and found["envelope"] == {"a": 1}
    assert await repo.get(uuid4()) is None
