# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The routed-chat recorder files each sovereign answer against the running job."""

from dataclasses import replace
from typing import Any
from uuid import uuid4

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.queue import make_job
from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
from vibey.application.engine.contracts.routed_chat_answer import RoutedChatAnswer
from vibey.application.engine.services.interfaces.routed_chat_recorder_interface import (
    RoutedChatRecorderInterface,
)
from vibey.application.engine.services.job_scope import JobScope
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.services.interfaces.ledger_routed_chat_recorder_interface import (
    LedgerRoutedChatRecorderInterface,
)
from vibey.infrastructure.engine.services.ledger_routed_chat_recorder import (
    LedgerRoutedChatRecorder,
)


class _Log:
    def __init__(self) -> None:
        self.warnings: list[tuple[str, dict[str, Any]]] = []

    def bind(self, **kwargs: Any) -> "_Log":
        return self

    def debug(self, event: str, **kwargs: Any) -> None: ...

    def info(self, event: str, **kwargs: Any) -> None: ...

    def error(self, event: str, **kwargs: Any) -> None: ...

    def warning(self, event: str, **kwargs: Any) -> None:
        self.warnings.append((event, kwargs))


REQUEST = PinnedChatRequest(
    system="SECRET-PROMPT",
    user="SECRET-QUESTION",
    schema={},
    model_pin="gpt-oss:20b",
    num_ctx=4096,
    caller="design.research",
)


def _answer(engine_id: str = "gptossloop") -> RoutedChatAnswer:
    return RoutedChatAnswer(
        value={"text": "SECRET-ANSWER"},
        loop_id="sovereignloop",
        engine_id=engine_id,
        seat="primary",
        model="gpt-oss:20b",
        run_id="run-1",
    )


class _Setup:
    def __init__(self) -> None:
        self.ledger = InMemoryLedgerRepository(projects=None)
        self.scope = JobScope()
        self.log = _Log()
        self.recorder = LedgerRoutedChatRecorder(
            ledger=self.ledger, scope=self.scope, logger=self.log
        )
        self.job = make_job(uuid4())


def test_it_satisfies_its_interfaces() -> None:
    recorder = LedgerRoutedChatRecorder(ledger=InMemoryLedgerRepository(projects=None))

    assert isinstance(recorder, LedgerRoutedChatRecorderInterface)
    assert isinstance(recorder, RoutedChatRecorderInterface)


async def test_an_answer_in_a_running_job_is_ledgered_against_it() -> None:
    s = _Setup()

    with s.scope.bound(s.job):
        await s.recorder.record(REQUEST, _answer())

    (event,) = s.ledger.events
    assert event.kind is EventKind.LOOP_ROUTED
    assert (event.project_id, event.job_id, event.cycle, event.phase) == (
        s.job.project_id,
        s.job.id,
        s.job.cycle,
        s.job.phase,
    )
    assert event.engine_id is EngineId.GPTOSSLOOP
    assert event.digest == Ledger.digest_event(event.payload)
    assert event.payload == {
        "loop_id": "sovereignloop",
        "engine_id": "gptossloop",
        "seat": "primary",
        "model": "gpt-oss:20b",
        "run_id": "run-1",
        "caller": "design.research",
        "model_pin": "gpt-oss:20b",
        "num_ctx": 4096,
    }
    assert "SECRET" not in str(event.payload)
    assert s.log.warnings == []


async def test_an_engine_this_vibey_does_not_know_stays_in_the_payload_only() -> None:
    s = _Setup()

    with s.scope.bound(s.job):
        await s.recorder.record(REQUEST, _answer("future-engine"))

    (event,) = s.ledger.events
    assert event.engine_id is None
    assert event.payload["engine_id"] == "future-engine"


async def test_an_answer_outside_a_job_is_logged_not_dropped() -> None:
    s = _Setup()

    await s.recorder.record(REQUEST, _answer())

    assert s.ledger.events == ()
    ((name, fields),) = s.log.warnings
    assert name == "sovereign_route_not_ledgered"
    assert (fields["reason"], fields["caller"], fields["run_id"]) == (
        "no running job",
        "design.research",
        "run-1",
    )
    assert "SECRET" not in str(fields)


async def test_a_job_in_an_unknown_phase_is_logged_not_ledgered() -> None:
    s = _Setup()
    job = replace(s.job, phase=UnrecognizedPhase("hyperdrive"))

    with s.scope.bound(job):
        await s.recorder.record(REQUEST, _answer())

    assert s.ledger.events == ()
    assert s.log.warnings[0][1]["reason"] == "unknown phase"
