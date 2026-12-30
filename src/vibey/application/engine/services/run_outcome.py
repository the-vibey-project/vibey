# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Shared "run an EngineAdapter, tail its events, record them to the BUILD
ledger" logic used by both build.implement and build.verify -- they differ
in what they ask an engine to do and what a completing verdict means, not
in how a run is driven or persisted."""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.services.engine_run_meter import EngineRunMeter
from vibey.application.engine.services.interfaces.build_ledger_interface import BuildLedgerInterface
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.run_outcome_interface import RunOutcomeInterface
from vibey.application.engine.services.interfaces.telemetry_tracer_interface import (
    TelemetryTracerInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)


@dataclass(frozen=True, slots=True)
class RunOutcome(RunOutcomeInterface):
    complete: bool
    capacity_rejected: bool
    exit_code: int | None = None
    """The engine process's exit code, when the adapter exposes the
    optional ``run_exit_code`` capability -- EXIT_CODE_WIND_DOWN here is
    the graceful-handoff signal. None for adapters without the capability
    or while the process is still running."""
    diagnostic_tail: str = ""
    """Bounded engine output retained for failure attribution."""
    capacity_state: str | None = None
    """The raw `capacity_state` from the CAPACITY_REJECTED event payload
    when one was seen (`auth_failed`, `credits_exhausted`,
    `window_exhausted`, or a domain class name). None when no rejection
    occurred or the event carried no state key."""
    timed_out_after: timedelta | None = None
    """The wall-clock limit the run exceeded, when it did. The run was then
    stopped mid-flight, so whatever it had said, it did not finish."""
    run_id: UUID | None = None
    terminal_status: str | None = None
    """The status the run directory ended on, when the adapter exposes the optional
    ``run_status`` capability."""
    verdict_seen: bool = False

    def incomplete_detail(self) -> str:
        """Why this run does not count as complete, with what a person needs to find it."""
        verdict = "says incomplete" if self.verdict_seen else "none"
        return (
            f"engine run did not report completion (run {self.run_id}, "
            f"status {self.terminal_status or 'unknown'}, verdict {verdict})"
        )

    def deadline_detail(self, descriptor: EngineDescriptor) -> str | None:
        """The failure detail for a run stopped at its wall-clock limit, or None.

        Charged to the engine (FailureClass.ENGINE) by both BUILD handlers: a session
        that never ends is the engine's fault far more often than the work's, three in a
        row open its circuit so the retry rotates away, and the job's bounded attempts
        still end in a park rather than a loop. Shared so the handlers cannot disagree.
        """
        if self.timed_out_after is None:
            return None
        minutes = self.timed_out_after.total_seconds() / 60
        return (
            f"engine {descriptor.engine_id.value} ran past its {minutes:g}-minute "
            "wall-clock limit and was stopped"
        )

    def misconfiguration_gate(
        self, descriptor: EngineDescriptor, work_item_id: str | None
    ) -> HumanGateRequest | None:
        """The human gate for a run that ended on its own backend's configuration.

        Exit 78 (EX_CONFIG) is the runner saying its backend cannot serve this run:
        claudeloop's `BackendMisconfigured` -- an unreachable local server, a model
        that is not pulled or fails to load, a context window too small for one
        request. No retry fixes any of that, and a retry burns an attempt of a
        bounded ladder on the same fault, so the job parks and asks for the fix.
        Answering the gate retries the job; the engine's own `doctor` names the cause.

        Returns None for any other exit, so both BUILD handlers ask the same question
        and cannot disagree about the answer.
        """
        if self.exit_code != Engine.EXIT_CODE_BACKEND_MISCONFIGURED:
            return None
        doctor = " ".join((descriptor.binary, "doctor", *descriptor.doctor_args))
        engine = descriptor.engine_id.value
        return HumanGateRequest(
            kind="engine_misconfigured",
            prompt=(
                f"engine {engine} stopped on work item {work_item_id!r} with exit "
                f"{Engine.EXIT_CODE_BACKEND_MISCONFIGURED}: its backend is misconfigured (an "
                "unreachable server, a model not pulled or failing to load, or a context "
                f"window too small). Run `{doctor}` to see which, fix it, then answer "
                "anything to retry."
            ),
        )

    @staticmethod
    async def run_and_record(
        engine: EngineAdapterInterface,
        ledger: BuildLedgerInterface,
        *,
        job: JobRecord,
        handle: RunHandle,
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
        tracer: TelemetryTracerInterface | None = None,
        deadline: timedelta | None = None,
        measurements: MeasurementPortInterface | None = None,
        clock: ClockInterface | None = None,
    ) -> RunOutcome:
        """Drive the run to its end, ledgering every event.

        With `measurements` (and the `clock` they need) the finished run is measured
        (8.g). A sink that fails fails the call, so the job's replay runs the engine
        again; an exception out of the tail records no measurement.
        """
        meter: EngineRunMeter | None = None
        if measurements is not None:
            if clock is None:
                raise ValueError("a measured run needs a clock")
            meter = EngineRunMeter(engine_id=engine.descriptor.engine_id, started_at=clock.now())
        # One id for the whole delivery, derived from the project; the run's own
        # identity moves to causation_id, which is already on LedgerEvent and was
        # always None. `handle.run_id` rather than a freshly minted uuid4: it is
        # the id the RunSpec was started with, so a ledger row joins to the run
        # directory the engine wrote.
        correlation_id = correlation.for_project(job.project_id).value
        complete = False
        verdict_seen = False
        capacity_rejected = False
        capacity_state: str | None = None
        diagnostics: list[str] = []
        turn_number = 0
        timed_out_after: timedelta | None = None
        # A hung session never ended its tail, and the worker's heartbeat kept the job's
        # lease alive meanwhile, so the reaper never reclaimed it and nothing said so. The
        # deadline bounds the whole session; past it the run is stopped and reported.
        limit = asyncio.timeout(None if deadline is None else deadline.total_seconds())
        try:
            async with limit:
                async for event in engine.tail(handle):
                    turn_span = (
                        tracer.trace_turn(
                            engine_id=engine.descriptor.engine_id,
                            turn_number=turn_number,
                            event_kind=event.kind,
                        )
                        if tracer is not None and event.kind == EventKind.TURN_COMPLETED.value
                        else contextlib.nullcontext()
                    )
                    with turn_span as span:
                        await ledger.record(
                            project_id=job.project_id,
                            cycle=job.cycle,
                            job_id=job.id,
                            engine_id=engine.descriptor.engine_id,
                            correlation_id=correlation_id,
                            causation_id=handle.run_id,
                            event=event,
                        )
                        if span is not None:
                            span.set_attribute("event_kind", event.kind)
                    if meter is not None:
                        meter.observe(event)
                    if event.kind == EventKind.TURN_COMPLETED.value:
                        turn_number += 1
                    if event.kind == EventKind.VERDICT_RENDERED.value:
                        verdict_seen = True
                        complete = complete or bool(event.payload.get("complete"))
                    if event.kind == EventKind.CAPACITY_REJECTED.value:
                        capacity_rejected = True
                        raw_state = event.payload.get("capacity_state")
                        if isinstance(raw_state, str) and raw_state.strip():
                            capacity_state = raw_state.strip()
                    for key in (
                        "stderr_tail",
                        "stdout",
                        "stderr",
                        "diagnostic",
                        "message",
                        "error",
                        "detail",
                        "output",
                    ):
                        value = event.payload.get(key)
                        if isinstance(value, str) and value.strip():
                            diagnostics.append(value.strip())
        except TimeoutError:
            if not limit.expired():
                raise  # the engine's own timeout, not ours: never reported as a deadline
            timed_out_after = deadline
            try:
                await engine.stop(handle)
            except Exception as exc:  # noqa: BLE001 - reported below, never swallowed
                diagnostics.append(f"engine run could not be stopped after its deadline: {exc}")

        # Read the exit code only after the tail drains: the adapter's process
        # reference stays alive until stop() releases it, and a pre-drain read
        # would race the process's own shutdown.
        exit_code: int | None = None
        read_exit_code = getattr(engine, "run_exit_code", None)
        if callable(read_exit_code):
            raw = read_exit_code(handle)
            if isinstance(raw, int):
                exit_code = raw
        terminal_status: str | None = None
        read_status = getattr(engine, "run_status", None)
        if callable(read_status):
            raw_status = read_status(handle)
            if isinstance(raw_status, str):
                terminal_status = raw_status
        read_diagnostics = getattr(engine, "diagnostic_tail", None)
        if callable(read_diagnostics):
            raw_diagnostics = read_diagnostics(handle)
            if isinstance(raw_diagnostics, str) and raw_diagnostics.strip():
                diagnostics.append(raw_diagnostics.strip())
        diagnostic_tail = "\n".join(diagnostics)[-8_000:]
        release_diagnostics = getattr(engine, "release_diagnostics", None)
        if callable(release_diagnostics):
            release_diagnostics(handle)
        outcome = RunOutcome(
            complete=complete,
            capacity_rejected=capacity_rejected,
            exit_code=exit_code,
            diagnostic_tail=diagnostic_tail,
            capacity_state=capacity_state,
            timed_out_after=timed_out_after,
            run_id=handle.run_id,
            terminal_status=terminal_status,
            verdict_seen=verdict_seen,
        )
        if meter is not None and measurements is not None and clock is not None:
            for measurement in meter.measurements(
                outcome=outcome, job=job, run_id=handle.run_id, ended_at=clock.now()
            ):
                await measurements.record(measurement)
        return outcome
