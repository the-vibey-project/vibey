# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""run_and_record's optional exit-code channel."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import make_job
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.services.run_outcome import RunOutcome
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.telemetry_tracer import TelemetryTracer


class _NoExitCodeEngine:
    """An adapter without the optional run_exit_code capability."""

    descriptor = ClaudeloopLocalDescriptors.CLAUDELOOP

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        return
        yield  # pragma: no cover


class _NullLedger:
    async def record(self, **kwargs: object) -> None:
        raise AssertionError("no events to record")


class _DiagnosticEngine(_NoExitCodeEngine):
    def run_exit_code(self, handle: RunHandle) -> int | None:
        return 137

    def diagnostic_tail(self, handle: RunHandle) -> str:
        return "AssertionError: FAILED while checking the work item"


class _EventDiagnosticEngine(_NoExitCodeEngine):
    def __init__(self) -> None:
        self.released = False

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        yield EngineEvent(
            kind="diagnostic",
            at=datetime.now(UTC),
            payload={"message": " ", "detail": "FAILED in the work item"},
        )

    def run_exit_code(self, handle: RunHandle) -> object:
        return "not-an-exit-code"

    def diagnostic_tail(self, handle: RunHandle) -> str:
        return "   "

    def release_diagnostics(self, handle: RunHandle) -> None:
        self.released = True


class _TurnEngine(_NoExitCodeEngine):
    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        del handle
        yield EngineEvent(kind="TurnCompleted", at=datetime.now(UTC), payload={})
        yield EngineEvent(kind="TurnCompleted", at=datetime.now(UTC), payload={})


def _handle() -> RunHandle:
    return RunHandle(
        run_id=uuid4(),
        engine_id=ClaudeloopLocalDescriptors.CLAUDELOOP.engine_id,
        run_dir=Path("/tmp/unused"),
        pid=None,
    )


async def test_adapter_without_the_capability_reports_no_exit_code() -> None:
    job = replace(make_job(uuid4()), kind="build.implement")

    outcome = await RunOutcome.run_and_record(
        _NoExitCodeEngine(),  # type: ignore[arg-type]
        _NullLedger(),
        job=job,
        handle=_handle(),
    )

    assert outcome.exit_code is None
    assert not outcome.complete
    assert not outcome.capacity_rejected


async def test_exit_code_outcome_keeps_diagnostics_for_failure_attribution() -> None:
    job = replace(make_job(uuid4()), kind="build.implement")

    outcome = await RunOutcome.run_and_record(
        _DiagnosticEngine(),  # type: ignore[arg-type]
        _NullLedger(),
        job=job,
        handle=_handle(),
    )

    assert outcome.exit_code == 137
    assert "AssertionError: FAILED" in outcome.diagnostic_tail


async def test_event_and_optional_diagnostics_are_retained_and_released() -> None:
    job = replace(make_job(uuid4()), kind="build.implement")
    engine = _EventDiagnosticEngine()

    outcome = await RunOutcome.run_and_record(
        engine,  # type: ignore[arg-type]
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=job,
        handle=_handle(),
    )

    assert outcome.exit_code is None
    assert outcome.diagnostic_tail == "FAILED in the work item"
    assert engine.released


async def test_turn_events_create_child_telemetry_spans() -> None:
    tracer = TelemetryTracer()
    job = replace(make_job(uuid4()), kind="build.implement")

    await RunOutcome.run_and_record(
        _TurnEngine(),
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=job,
        handle=_handle(),
        tracer=tracer,
    )

    spans = tracer.get_finished_spans()
    assert [span.name for span in spans] == ["turn", "turn"]
    assert [span.attributes["turn_number"] for span in spans] == [0, 1]
    assert all(span.attributes["engine_id"] == "claudeloop" for span in spans)


async def test_misconfiguration_gate_returns_none_for_non_78_exit() -> None:
    """misconfiguration_gate returns None for any exit except 78."""
    from vibey.domain.engine.services.engine import Engine

    class _Exit77Engine(_NoExitCodeEngine):
        def run_exit_code(self, handle: RunHandle) -> int | None:
            return Engine.EXIT_CODE_BACKEND_MISCONFIGURED - 1

    job = replace(make_job(uuid4()), kind="build.implement")
    outcome = await RunOutcome.run_and_record(
        _Exit77Engine(),  # type: ignore[arg-type]
        _NullLedger(),
        job=job,
        handle=_handle(),
    )

    assert outcome.misconfiguration_gate(ClaudeloopLocalDescriptors.CLAUDELOOP, "item") is None


class _CapacityNoStateEngine(_NoExitCodeEngine):
    """Engine that emits CAPACITY_REJECTED without capacity_state."""

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        del handle
        yield EngineEvent(
            kind="CapacityRejected",
            at=datetime.now(UTC),
            payload={"detail": "rate limited"},
        )


async def test_capacity_rejected_without_state_defaults_to_none() -> None:
    """CAPACITY_REJECTED with missing/empty capacity_state leaves capacity_state None."""
    job = replace(make_job(uuid4()), kind="build.implement")

    outcome = await RunOutcome.run_and_record(
        _CapacityNoStateEngine(),  # type: ignore[arg-type]
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=job,
        handle=_handle(),
    )

    assert outcome.capacity_rejected is True
    assert outcome.capacity_state is None


# ── the wall-clock limit (a hung session never wedges its job) ──────────────


class _HangingEngine(_NoExitCodeEngine):
    """Emits one turn, then hangs -- the shape a wedged session takes. The worker's
    heartbeat kept such a job's lease alive, so nothing ever reclaimed it."""

    def __init__(self, *, stop_raises: bool = False) -> None:
        self.stopped = 0
        self._stop_raises = stop_raises

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        del handle
        yield EngineEvent(kind="TurnCompleted", at=datetime.now(UTC), payload={})
        await asyncio.Event().wait()  # never set
        yield EngineEvent(
            kind="TurnCompleted", at=datetime.now(UTC), payload={}
        )  # pragma: no cover

    async def stop(self, handle: RunHandle) -> object:
        del handle
        self.stopped += 1
        if self._stop_raises:
            raise RuntimeError("runner already gone")
        return None


async def test_a_run_past_its_deadline_is_stopped_and_reported() -> None:
    engine = _HangingEngine()
    job = replace(make_job(uuid4()), kind="build.implement")

    outcome = await RunOutcome.run_and_record(
        engine,  # type: ignore[arg-type]
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=job,
        handle=_handle(),
        deadline=timedelta(milliseconds=50),
    )

    assert outcome.timed_out_after == timedelta(milliseconds=50)
    assert not outcome.complete
    assert engine.stopped == 1


async def test_a_failing_stop_is_reported_not_swallowed() -> None:
    engine = _HangingEngine(stop_raises=True)
    job = replace(make_job(uuid4()), kind="build.implement")

    outcome = await RunOutcome.run_and_record(
        engine,  # type: ignore[arg-type]
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=job,
        handle=_handle(),
        deadline=timedelta(milliseconds=50),
    )

    assert outcome.timed_out_after is not None
    assert "could not be stopped" in outcome.diagnostic_tail
    assert "runner already gone" in outcome.diagnostic_tail


async def test_a_run_inside_its_deadline_is_untouched() -> None:
    job = replace(make_job(uuid4()), kind="build.implement")

    outcome = await RunOutcome.run_and_record(
        _TurnEngine(),  # type: ignore[arg-type]
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=job,
        handle=_handle(),
        deadline=timedelta(minutes=5),
    )

    assert outcome.timed_out_after is None


class _OwnTimeoutEngine(_NoExitCodeEngine):
    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        del handle
        raise TimeoutError("the engine's own socket timed out")
        yield  # pragma: no cover


async def test_an_engines_own_timeout_is_never_mistaken_for_the_deadline() -> None:
    job = replace(make_job(uuid4()), kind="build.implement")

    with pytest.raises(TimeoutError, match="own socket"):
        await RunOutcome.run_and_record(
            _OwnTimeoutEngine(),  # type: ignore[arg-type]
            LedgerViews.build(InMemoryLedgerRepository(None)),
            job=job,
            handle=_handle(),
            deadline=timedelta(minutes=5),
        )


def test_the_deadline_detail_names_the_engine_and_the_limit() -> None:
    from vibey.application.engine.services.run_outcome import RunOutcome

    assert (
        RunOutcome(complete=False, capacity_rejected=False).deadline_detail(
            ClaudeloopLocalDescriptors.CLAUDELOOP
        )
        is None
    )
    detail = RunOutcome(
        complete=True, capacity_rejected=False, timed_out_after=timedelta(minutes=240)
    ).deadline_detail(ClaudeloopLocalDescriptors.CLAUDELOOP)
    assert detail == ("engine claudeloop ran past its 240-minute wall-clock limit and was stopped")
