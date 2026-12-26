# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Gate and project rows read the same from asyncpg and from the ORM seam (#601; no database)."""

from datetime import UTC, datetime
from uuid import uuid4

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.infrastructure.engine.models.project_row_mapper import ProjectRowMapper
from vibey.infrastructure.engine.repositories.human_gate_row_mapper import HumanGateRowMapper
from vibey.infrastructure.engine.repositories.interfaces.human_gate_row_mapper_interface import (
    HumanGateRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)

AT = datetime(2026, 1, 1, tzinfo=UTC)


def gate(**changed: object) -> dict[str, object]:
    base: dict[str, object] = {
        "gate_id": uuid4(),
        "project_id": uuid4(),
        "job_id": None,
        "kind": "question",
        "prompt": "?",
        "options": ["a", "b"],
        "default_answer": None,
        "answer": {"choice": "a"},
        "raised_at": AT,
        "timeout_at": None,
        "answered_at": AT,
        "answered_by": "me",
        "answer_request_id": "r",
    }
    return base | changed


def test_text_and_decoded_json_rows_map_the_same() -> None:
    mapper = HumanGateRowMapper()
    assert isinstance(mapper, HumanGateRowMapperInterface)
    row = gate()

    text = mapper.read(row | {"options": '["a", "b"]', "answer": '{"choice": "a"}'})

    assert mapper.read(row) == text
    assert text.options == ("a", "b")
    assert mapper.read(gate(answer=None)).answer is None


def test_a_project_row_reads_its_config_in_either_shape() -> None:
    row: dict[str, object] = {
        "id": uuid4(),
        "name": "p",
        "repo_path": "/r",
        "phase": "build",
        "cycle": 1,
        "max_cycles": 2,
        "config": {"k": 1},
        "created_at": AT,
        "updated_at": AT,
    }
    mapper = ProjectRowMapper()

    assert mapper.to_record(row) == mapper.to_record(row | {"config": '{"k": 1}'})


async def test_the_repository_reads_through_the_seam() -> None:
    stored = gate()
    repo = PostgresHumanGateRepository(FakeOrm(FakeResult([stored]), FakeResult()))

    found = await repo.get(uuid4())

    assert found is not None and found.gate_id == stored["gate_id"]
    assert await repo.get(uuid4()) is None
