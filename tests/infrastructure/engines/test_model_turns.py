# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Direct local-model calls as ledgered turns (#631, sub-doctrines 7.c and 8.g)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.fakes.http import ScriptedOllamaTransport
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.projects import InMemoryProjectRepository
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger_spend_rule import LedgerSpendRule
from vibey.infrastructure.engine.models.model_turn_end import ModelTurnEnd
from vibey.infrastructure.engine.models.model_turn_start import ModelTurnStart
from vibey.infrastructure.engine.services.interfaces.model_turn_recorder_interface import (
    ModelTurnRecorderInterface,
)
from vibey.infrastructure.engine.services.ledger_model_turn_recorder import (
    LedgerModelTurnRecorder,
)
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient

T0 = datetime(2026, 12, 25, 9, 0, tzinfo=UTC)


class Rig:
    def __init__(self) -> None:
        self.ledger = InMemoryLedgerRepository(projects=None)
        self.projects = InMemoryProjectRepository()

    async def project(self, tmp_path: Path, phase: Phase = Phase.DESIGN) -> UUID:
        record = await self.projects.create("turns", tmp_path, max_cycles=3, config={})
        await self.projects.transition(record.project_id, expected=Phase.INTAKE, to=phase)
        return record.project_id

    def recorder(self, project_id: UUID) -> LedgerModelTurnRecorder:
        return LedgerModelTurnRecorder(
            ledger=self.ledger,
            projects=self.projects,
            project_id=project_id,
            engine_id=EngineId.GPTOSSLOOP,
        )

    async def turns(self, project_id: UUID) -> list[LedgerEvent]:
        kinds = {EventKind.TURN_REQUESTED, EventKind.TURN_COMPLETED}
        return [e for e in await self.ledger.all_for_project(project_id) if e.kind in kinds]


def _start(endpoint: str = "http://localhost:11434") -> ModelTurnStart:
    return ModelTurnStart(
        turn_id=uuid4(),
        model="gpt-oss:20b",
        endpoint=endpoint,
        prompt_chars=120,
        num_ctx=4096,
        answer_keys=("questions",),
        started_at=T0,
    )


def _end(start: ModelTurnStart, error: str | None = None) -> ModelTurnEnd:
    return ModelTurnEnd(
        start=start,
        ended_at=T0 + timedelta(milliseconds=2500),
        input_tokens=12,
        output_tokens=3,
        server_timings={"total_ms": 2400, "eval_ms": 900},
        error=error,
        attempts=2,
    )


async def test_a_request_is_ledgered_in_the_projects_current_cycle_and_phase(
    tmp_path: Path,
) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    start = _start()

    await rig.recorder(project_id).requested(start)

    (event,) = await rig.turns(project_id)
    assert event.kind is EventKind.TURN_REQUESTED
    assert (event.phase, event.cycle) == (Phase.DESIGN, 1)
    assert event.engine_id is EngineId.GPTOSSLOOP
    assert event.job_id is None
    assert event.causation_id is None
    assert event.provenance is Provenance.AGENT
    assert event.correlation_id == DeliveryCorrelation().for_project(project_id).value
    assert event.produced_at == T0
    assert event.payload == {
        "turn_id": str(start.turn_id),
        "model": "gpt-oss:20b",
        "endpoint": "http://localhost:11434",
        "prompt_chars": 120,
        "num_ctx": 4096,
        "answer_keys": ["questions"],
        "started_at": T0.isoformat(),
        "path": "direct",
    }


async def test_a_completion_points_at_its_request_with_tokens_timings_and_zero_cost(
    tmp_path: Path,
) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    start = _start()

    await recorder.requested(start)
    await recorder.completed(_end(start))

    request, completion = await rig.turns(project_id)
    assert completion.kind is EventKind.TURN_COMPLETED
    assert completion.causation_id == request.event_id
    assert completion.produced_at == T0 + timedelta(milliseconds=2500)
    assert completion.payload == {
        "turn_id": str(start.turn_id),
        "model": "gpt-oss:20b",
        "input_tokens": 12,
        "output_tokens": 3,
        "started_at": T0.isoformat(),
        "ended_at": (T0 + timedelta(milliseconds=2500)).isoformat(),
        "duration_ms": 2500,
        "server_timings": {"total_ms": 2400, "eval_ms": 900},
        "attempts": 2,
        "cost_usd": 0.0,
        "outcome": "ok",
        "error": None,
        "path": "direct",
    }


async def test_a_failed_exchange_is_ledgered_as_an_error_outcome(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    start = _start()

    await recorder.requested(start)
    await recorder.completed(_end(start, error="OSError: connection refused"))

    completion = (await rig.turns(project_id))[1]
    assert completion.payload["outcome"] == "error"
    assert completion.payload["error"] == "OSError: connection refused"


async def test_endpoint_credentials_never_reach_the_ledger(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    start = _start("http://someone:hunter2@gpu.lan:11434/ollama?key=abc")

    await recorder.requested(start)
    await recorder.completed(_end(start, error=f"ValueError: {start.endpoint} said no"))

    request, completion = await rig.turns(project_id)
    assert request.payload["endpoint"] == "http://gpu.lan:11434/ollama"
    assert completion.payload["error"] == "ValueError: http://gpu.lan:11434/ollama said no"


async def test_a_completion_keeps_the_phase_of_its_request(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    start = _start()

    await recorder.requested(start)
    await rig.projects.transition(project_id, expected=Phase.DESIGN, to=Phase.BUILD)
    await recorder.completed(_end(start))

    assert (await rig.turns(project_id))[1].phase is Phase.DESIGN


async def test_an_unknown_project_is_refused() -> None:
    rig = Rig()
    stranger = uuid4()

    with pytest.raises(LookupError, match="unknown project"):
        await rig.recorder(stranger).requested(_start())

    assert await rig.turns(stranger) == []


async def test_a_project_in_an_unknown_phase_is_refused(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    record = await rig.projects.get(project_id)
    assert record is not None
    rig.projects._store(replace(record, phase=UnrecognizedPhase("chanting")))

    with pytest.raises(ValueError, match="'chanting', which this vibey does not know"):
        await rig.recorder(project_id).requested(_start())

    assert await rig.turns(project_id) == []


async def test_a_completion_without_its_request_is_refused(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)

    with pytest.raises(LookupError, match="never requested"):
        await rig.recorder(project_id).completed(_end(_start()))

    assert await rig.turns(project_id) == []


async def test_a_failed_request_append_leaves_no_open_turn(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    start = _start()
    rig.ledger.fail_next_append(RuntimeError("database gone"))

    with pytest.raises(RuntimeError):
        await recorder.requested(start)
    with pytest.raises(LookupError, match="never requested"):
        await recorder.completed(_end(start))


async def test_a_failed_completion_append_keeps_the_turn_retryable(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    start = _start()
    await recorder.requested(start)
    rig.ledger.fail_next_append(RuntimeError("database gone"))

    with pytest.raises(RuntimeError):
        await recorder.completed(_end(start))
    await recorder.completed(_end(start))

    assert [e.kind for e in await rig.turns(project_id)] == [
        EventKind.TURN_REQUESTED,
        EventKind.TURN_COMPLETED,
    ]


async def test_two_interleaved_turns_complete_independently(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    first, second = _start(), _start()

    await recorder.requested(first)
    await recorder.requested(second)
    await recorder.completed(_end(second))
    await recorder.completed(_end(first))

    events = await rig.turns(project_id)
    requests = {e.payload["turn_id"]: e.event_id for e in events[:2]}
    for completion in events[2:]:
        assert completion.causation_id == requests[completion.payload["turn_id"]]


async def test_the_spend_rule_counts_a_direct_turn_at_zero_dollars(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    recorder = rig.recorder(project_id)
    start = _start()
    await recorder.requested(start)
    await recorder.completed(_end(start))

    spend = LedgerSpendRule().spend_of((await rig.turns(project_id))[1])

    assert spend is not None
    assert (spend.turn_completed_events, spend.dollars) == (1, 0.0)


async def test_a_chat_exchange_lands_a_request_and_a_completion(tmp_path: Path) -> None:
    rig = Rig()
    project_id = await rig.project(tmp_path)
    transport = ScriptedOllamaTransport(
        {"message": {"content": '{"questions": []}'}, "prompt_eval_count": 12, "eval_count": 3}
    )
    client = OllamaChatClient(transport=transport, turns=rig.recorder(project_id))

    await client.ask("system", "user", "json")

    assert [e.kind for e in await rig.turns(project_id)] == [
        EventKind.TURN_REQUESTED,
        EventKind.TURN_COMPLETED,
    ]


def test_the_recorder_is_its_declared_seam() -> None:
    rig = Rig()
    assert isinstance(rig.recorder(uuid4()), ModelTurnRecorderInterface)
