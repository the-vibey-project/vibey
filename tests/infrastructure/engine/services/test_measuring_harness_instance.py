# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every answer the test harness gives is measured (#651, sub-doctrine 8.g)."""

import dataclasses
from datetime import timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes import harness_fakes, system
from tests.fakes import harness_instance as fake_instance
from tests.fakes import measurement as fake_measurement
from vibey.domain.engine.contracts import test_run_request as trr
from vibey.domain.engine.models import (
    answer_status,
    machine_load,
    measured_outcome,
    metric,
    subject_kind,
    test_environment,
    test_outcome,
    test_run_result,
)
from vibey.domain.engine.models import test_selection as selection_model
from vibey.domain.engine.services import test_run_record
from vibey.infrastructure.engine.services import measuring_harness_instance as measuring
from vibey.infrastructure.engine.services.interfaces import (
    harness_instance_interface,
    measuring_harness_instance_interface,
)

Status = answer_status.AnswerStatus
Outcome = test_outcome.TestOutcome
Measured = measured_outcome.MeasuredOutcome
Metric = metric.Metric
ID = UUID(int=7)


class Slow:
    """The inner instance: advances the clock as a run would, then answers."""

    def __init__(self, clock: system.FakeClock, inner: object) -> None:
        self.clock = clock
        self.inner = inner

    async def handle(self, request: trr.TestRunRequest, *, delivery_count: int = 0) -> object:
        self.clock.advance(timedelta(seconds=2))
        return await self.inner.handle(request, delivery_count=delivery_count)

    async def abandon_current(self) -> None:
        await self.inner.abandon_current()


def _request(clock: system.FakeClock, *, command: tuple[str, ...], ago: float = 30) -> object:
    requested = clock.now() - timedelta(seconds=ago)
    return trr.TestRunRequest(
        request_id=uuid4(),
        cwd="/work",
        selection=selection_model.TestSelection(command, (), ()),
        environment=test_environment.TestEnvironment("p", "d", "unset", ()),
        env=(),
        fresh=False,
        grant=False,
        requested_at=requested,
        start_by=requested + timedelta(seconds=3600),
        requester="test",
    )


def _result(
    status: answer_status.AnswerStatus,
    outcome: test_outcome.TestOutcome | None,
    *,
    run_id: UUID | None = None,
    key: str | None = "a" * 64,
) -> test_run_result.TestRunResult:
    return test_run_result.TestRunResult(
        request_id=uuid4(),
        status=status,
        backend="local",
        run_id=run_id or uuid4(),
        key=key,
        outcome=outcome,
        exit_code=None,
        flaky=False,
        flaky_runs=(),
        recorded_at=None,
        tested_tree=None,
        output_tail="",
        gate_reports=(),
        detail="",
        log_path=None,
    )


class Rig:
    def __init__(self, *results: test_run_result.TestRunResult) -> None:
        self.clock = system.FakeClock()
        self.inner = fake_instance.ScriptedHarnessInstance(results)
        self.store = harness_fakes.InMemoryTestRunStore(clock=self.clock.now)
        self.port = fake_measurement.InMemoryMeasurements()
        self.instance = measuring.MeasuringHarnessInstance(
            Slow(self.clock, self.inner),
            store=self.store,
            measurements=self.port,
            clock=self.clock,
            ids=lambda: ID,
        )

    async def handle(
        self, *, command: tuple[str, ...] = ("uv", "run", "--no-sync", "pytest"), ago: float = 30
    ) -> test_run_result.TestRunResult:
        return await self.instance.handle(_request(self.clock, command=command, ago=ago))


def _seed(rig: Rig, run_id: UUID, *, load: machine_load.MachineLoad | None) -> None:
    record = test_run_record.TestRunRecord(
        run_id=run_id,
        request_id=uuid4(),
        key="a" * 64,
        attempt=0,
        cwd="/work",
        selection=selection_model.TestSelection(("pytest",), (), ()),
        environment=test_environment.TestEnvironment("p", "d", "unset", ()),
        requester="test",
        instance="t",
        pid=1,
        delivery_count=0,
        started_at=rig.clock.now(),
        tree_before="wt1:a",
        load_before=None,
        log_path="memory:/x.log",
    )
    stored = rig.store.begin(record)
    rig.store.finish(
        dataclasses.replace(
            stored, outcome=Outcome.PASSED, finished_at=rig.clock.now(), load_after=load
        )
    )


async def test_an_executed_run_records_latency_wait_and_load() -> None:
    run_id = uuid4()
    rig = Rig(_result(Status.EXECUTED, Outcome.PASSED, run_id=run_id))
    _seed(rig, uuid4(), load=None)
    _seed(rig, run_id, load=machine_load.MachineLoad(1.5, 1, 1, 8))

    result = await rig.handle()

    (m,) = rig.port.recorded
    assert result.run_id == run_id
    assert (m.measurement_id, m.outcome, m.detail) == (ID, Measured.OK, "executed:passed")
    assert m.subject.kind is subject_kind.SubjectKind.TEST_RUN
    assert m.subject.name == "uv run --no-sync pytest"
    assert (m.instance, m.causation_id, m.scope) == ("local", run_id, None)
    assert m.duration_seconds == 2.0
    assert m.by_metric == {
        Metric.LATENCY_SECONDS: 2.0,
        Metric.WAIT_SECONDS: 30.0,
        Metric.CPU_LOAD_1M: 1.5,
    }


async def test_a_reused_answer_is_measured_by_its_outcome() -> None:
    run_id = uuid4()
    rig = Rig(_result(Status.REUSED, Outcome.FAILED, run_id=run_id))
    _seed(rig, run_id, load=machine_load.MachineLoad(1.5, 1, 1, 8))

    await rig.handle()

    (m,) = rig.port.recorded
    assert (m.outcome, m.detail) == (Measured.FAILED, "reused:failed")
    assert Metric.CPU_LOAD_1M not in m.by_metric


@pytest.mark.parametrize(
    ("status", "outcome", "detail"),
    [
        (Status.SATURATED, Measured.REJECTED, "saturated"),
        (Status.PARKED, Measured.REJECTED, "parked"),
        (Status.STILL_RUNNING, Measured.SAMPLED, "still running"),
    ],
)
async def test_refusals_and_running_answers_are_measured(
    status: answer_status.AnswerStatus, outcome: measured_outcome.MeasuredOutcome, detail: str
) -> None:
    ran = Outcome.CRASHED if status is Status.PARKED else None
    rig = Rig(_result(status, ran))

    await rig.handle()

    (m,) = rig.port.recorded
    assert (m.outcome, m.detail) == (outcome, detail)


@pytest.mark.parametrize("outcome", list(Outcome))
async def test_every_test_outcome_maps_to_a_measured_outcome(
    outcome: test_outcome.TestOutcome,
) -> None:
    expected = {
        Outcome.PASSED: Measured.OK,
        Outcome.FAILED: Measured.FAILED,
        Outcome.CRASHED: Measured.FAILED,
        Outcome.TIMED_OUT: Measured.TIMED_OUT,
        Outcome.UNEXECUTABLE: Measured.REJECTED,
        Outcome.ABANDONED: Measured.CANCELLED,
    }
    rig = Rig(_result(Status.EXECUTED, outcome))

    await rig.handle()

    (m,) = rig.port.recorded
    assert (m.outcome, m.detail) == (expected[outcome], f"executed:{outcome.value}")


@pytest.mark.parametrize("key", ["unkeyed", "a" * 64])
async def test_an_executed_answer_with_no_stored_attempt_records_no_load(key: str) -> None:
    rig = Rig(_result(Status.EXECUTED, Outcome.PASSED, key=key))

    await rig.handle()

    assert Metric.CPU_LOAD_1M not in rig.port.recorded[0].by_metric


async def test_a_request_made_after_the_clock_waits_zero_seconds() -> None:
    rig = Rig()

    await rig.handle(ago=-5)

    assert rig.port.recorded[0].by_metric[Metric.WAIT_SECONDS] == 0.0


@pytest.mark.parametrize(
    ("command", "name"),
    [(("x" * 300,), "x" * 200), (("a\nb",), "a b"), ((" ",), "test run")],
)
async def test_an_odd_command_still_names_a_subject(command: tuple[str, ...], name: str) -> None:
    rig = Rig()

    await rig.handle(command=command)

    assert rig.port.recorded[0].subject.name == name


async def test_a_failing_instance_is_recorded_and_reraised() -> None:
    rig = Rig()
    rig.inner.fail_next = RuntimeError("x" * 600)

    with pytest.raises(RuntimeError):
        await rig.handle()

    (m,) = rig.port.recorded
    assert (m.outcome, m.instance, m.causation_id) == (Measured.FAILED, "", None)
    assert m.detail == ("RuntimeError: " + "x" * 600)[:500]


async def test_a_measurement_that_cannot_be_recorded_is_not_hidden() -> None:
    rig = Rig()
    rig.port.fail_next(OSError("disk full"))

    with pytest.raises(OSError, match="disk full"):
        await rig.handle()


async def test_abandon_is_delegated() -> None:
    rig = Rig()

    await rig.instance.abandon_current()

    assert rig.inner.abandoned == 1 and rig.port.recorded == []


def test_the_wrapper_satisfies_its_interfaces() -> None:
    instance = Rig().instance
    assert isinstance(instance, harness_instance_interface.HarnessInstanceInterface)
    assert isinstance(
        instance, measuring_harness_instance_interface.MeasuringHarnessInstanceInterface
    )
