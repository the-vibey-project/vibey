# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ULTRA control store records nothing under a phase this vibey does not know."""

import dataclasses
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.infrastructure.engine.repositories.postgres_ultra_control_store import (
    PostgresUltraControlStore,
)
from vibey.infrastructure.engine.services.interfaces.postgres_ultra_control_store_interface import (
    PostgresUltraControlStoreInterface,
)

NOW = datetime(2026, 9, 25, tzinfo=UTC)


class _Result:
    def mappings(self) -> "_Result":
        return self

    def first(self) -> dict[str, object]:
        return {"row": True}


class _Conn:
    async def execute(self, statement: object) -> _Result:
        return _Result()


class _Orm:
    @asynccontextmanager
    async def transaction(self):  # type: ignore[no-untyped-def]
        yield _Conn()


class _Rows:
    def __init__(self, record: ProjectRecord) -> None:
        self.record = record

    def to_record(self, row: object) -> ProjectRecord:
        return self.record


async def test_an_unknown_phase_is_refused_and_nothing_is_appended() -> None:
    record = ProjectRecord(
        project_id=uuid4(),
        name="p",
        repo_path=Path("/tmp/p"),
        phase=Phase.BUILD,
        cycle=1,
        max_cycles=3,
        config={},
        created_at=NOW,
        updated_at=NOW,
    )
    record = dataclasses.replace(record, phase=UnrecognizedPhase("hyperspace"))
    store = PostgresUltraControlStore(_Orm(), rows=_Rows(record))  # type: ignore[arg-type]
    assert isinstance(store, PostgresUltraControlStoreInterface)
    with pytest.raises(WrongPhase, match="hyperspace"):
        await store.record(record.project_id, EventKind.ULTRA_STOPPED, {}, at=NOW)
