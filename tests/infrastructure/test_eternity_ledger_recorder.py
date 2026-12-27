# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A back-off reaches the project's ledger, and a failed write does not stop a worker (#1178)."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.system import FakeClock
from vibey.domain.engine.models.eternity_hold import EternityHold
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.provenance import Provenance
from vibey.infrastructure.engine.services.eternity_ledger_recorder import EternityLedgerRecorder
from vibey.infrastructure.engine.services.interfaces.eternity_ledger_recorder_interface import (
    EternityLedgerRecorderInterface,
)

HOLD = EternityHold("host", "backing off 60s: free memory 5%")


async def test_a_back_off_is_one_trusted_event(tmp_path: Path) -> None:
    ledger, projects = InMemoryLedgerRepository(None), InMemoryProjectRepository()
    project = await projects.create("p", tmp_path, max_cycles=3, config={})
    recorder = EternityLedgerRecorder(
        ledger=ledger, projects=projects, clock=FakeClock(), logger=RecordingLogger()
    )

    await recorder.backed_off(project.project_id, HOLD, owner="w1")

    (event,) = ledger.events
    assert isinstance(recorder, EternityLedgerRecorderInterface)
    assert event.kind is EventKind.ETERNITY_BACKED_OFF
    assert event.provenance is Provenance.TRUSTED
    assert event.payload == {"owner": "w1", "detail": HOLD.detail}


async def test_an_unknown_project_or_a_broken_store_is_logged_not_raised() -> None:
    class _Broken(InMemoryProjectRepository):
        async def get(self, *args: object, **kwargs: object) -> None:
            raise RuntimeError("database gone")

    ledger, log = InMemoryLedgerRepository(None), RecordingLogger()
    for projects in (InMemoryProjectRepository(), _Broken()):
        recorder = EternityLedgerRecorder(
            ledger=ledger, projects=projects, clock=FakeClock(), logger=log
        )
        await recorder.backed_off(uuid4(), HOLD, owner="w1")

    assert not ledger.events
    assert [line.event for line in log.lines] == ["eternity.unledgered", "eternity.ledger_failed"]
