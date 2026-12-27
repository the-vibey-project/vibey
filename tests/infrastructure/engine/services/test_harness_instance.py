# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The instance runs a request once, answers repeats and parks what dies (#455, 8.e)."""

import asyncio
import dataclasses
import time
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes import harness_fakes, system
from tests.fakes import harness_instance as fake
from vibey.domain.engine.contracts import test_run_request as trr
from vibey.domain.engine.models import (
    answer_status,
    gate_report,
    recorded_attempt,
    reuse_decision,
    reuse_verdict,
    test_environment,
    test_outcome,
)
from vibey.domain.engine.models import test_selection as selection_model
from vibey.domain.engine.services import (
    coverage_gate,
    test_harness_codec,
    test_outcome_policy,
    test_reuse_policy,
    test_run_record_codec,
)
from vibey.domain.engine.services.value_digest import ValueDigest
from vibey.infrastructure.engine.models import execution_outcome
from vibey.infrastructure.engine.services import (
    coverage_data_keeper,
    file_test_run_store,
    harness_child_environment,
    machine_lock,
)
from vibey.infrastructure.engine.services import harness_instance as hi
from vibey.infrastructure.engine.services import test_harness_settings as settings_module
from vibey.infrastructure.engine.services.interfaces import harness_instance_interface

Outcome = test_outcome.TestOutcome
Status = answer_status.AnswerStatus


class Digest:
    """A scripted tree digest: the queued values first, then the standing one."""

    def __init__(self) -> None:
        self.value = "wt1:a"
        self.queued: list[str] = []

    async def digest(self, cwd: Path) -> str:
        return self.queued.pop(0) if self.queued else self.value


class Executor:
    """Records what it is asked to run and writes what a run would write."""

    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.exit_code: int | None = 0
        self.timed_out = False
        self.unexecutable = False
        self.detail = ""
        self.coverage = True
        self.stopped = 0
        self.release: asyncio.Event | None = None

    async def run(
        self,
        *,
        argv: tuple[str, ...],
        cwd: Path,
        env: Mapping[str, str],
        bound_seconds: float,
        log_path: Path,
        pass_fds: tuple[int, ...] = (),
    ) -> execution_outcome.ExecutionOutcome:
        self.calls.append(
            {"argv": argv, "cwd": cwd, "env": dict(env), "bound": bound_seconds, "fds": pass_fds}
        )
        log_path.write_text("ran\n")
        if self.coverage:
            Path(env["COVERAGE_FILE"]).write_text("data")
        if self.release is not None:
            await self.release.wait()
        return execution_outcome.ExecutionOutcome(
            exit_code=self.exit_code,
            timed_out=self.timed_out,
            unexecutable=self.unexecutable,
            detail=self.detail,
            duration_seconds=1.0,
            output_tail="ran\n",
            load_before=None,
            load_after=None,
        )

    def tail(self, log_path: Path) -> str:
        return log_path.read_text() if log_path.exists() else ""

    async def stop(self) -> bool:
        self.stopped += 1
        if self.release is not None:
            self.release.set()
        return True


class Gates:
    def __init__(self) -> None:
        self.calls = 0
        self.passed = True

    async def check(
        self,
        *,
        cwd: Path,
        data_file: Path,
        gates: Sequence[coverage_gate.CoverageGate],
        env: Mapping[str, str],
    ) -> tuple[gate_report.GateReport, ...]:
        self.calls += 1
        return tuple(
            gate_report.GateReport(g.include, g.fail_under, self.passed, 0, "") for g in gates
        )


class Unheld:
    """A policy that reuses an attempt no store holds."""

    def decide(
        self,
        attempts: Sequence[recorded_attempt.RecordedAttempt],
        *,
        now: datetime,
        fresh: bool,
        grant: bool,
    ) -> reuse_decision.ReuseDecision:
        attempt = recorded_attempt.RecordedAttempt(str(uuid4()), 1, None, None, True, False)
        return reuse_decision.ReuseDecision(
            reuse_verdict.ReuseVerdict.REUSE, attempt, False, (), "r"
        )


class Rig:
    def __init__(self, tmp_path: Path) -> None:
        self.work = tmp_path / "work"
        self.work.mkdir()
        self.settings = settings_module.TestHarnessSettings.from_sources(
            None,
            {
                "HOME": str(tmp_path),
                "VIBEY_HARNESS_STATE_DIR": str(tmp_path / "state"),
                "VIBEY_HARNESS_ROOT": str(tmp_path),
            },
            hostname="test",
        )
        messages = test_harness_codec.TestHarnessCodec()
        self.store = file_test_run_store.FileTestRunStore(
            self.settings.state_dir,
            messages=messages,
            records=test_run_record_codec.TestRunRecordCodec(messages),
        )
        self.store.ensure()
        self.lock = machine_lock.MachineLock(self.settings.lock_path, poll_seconds=0.01)
        self.digest = Digest()
        self.executor = Executor()
        self.gates = Gates()
        self.keeper = coverage_data_keeper.CoverageDataKeeper()
        self.clock = system.FakeClock()
        self.instance = self.build()

    def build(self, *, reuse: Unheld | None = None) -> hi.HarnessInstance:
        return hi.HarnessInstance(
            settings=self.settings,
            store=self.store,
            lock=self.lock,
            digest=self.digest,
            executor=self.executor,
            child_env=harness_child_environment.HarnessChildEnvironment(self.settings.base_env),
            gates=self.gates,
            keeper=self.keeper,
            reuse=reuse
            or test_reuse_policy.TestReusePolicy(self.settings.pass_ttl, self.settings.fail_ttl),
            outcomes=test_outcome_policy.TestOutcomePolicy(),
            clock=self.clock,
            instance_environ={"PATH": "/bin"},
            backend="local",
            pid=7,
        )

    def request(
        self,
        *,
        cwd: Path | None = None,
        command: tuple[str, ...] | None = None,
        argv: tuple[str, ...] = (),
        gates: tuple[coverage_gate.CoverageGate, ...] = (),
        env: tuple[tuple[str, str], ...] = (),
        grant: bool = False,
        fresh: bool = False,
        wait: float = 3600,
    ) -> trr.TestRunRequest:
        now = self.clock.now()
        return trr.TestRunRequest(
            request_id=uuid4(),
            cwd=str(cwd or self.work),
            selection=selection_model.TestSelection(command or self.settings.command, argv, gates),
            environment=test_environment.TestEnvironment(
                "p", "d", "unset", tuple((n, ValueDigest.of(v)) for n, v in env)
            ),
            env=env,
            fresh=fresh,
            grant=grant,
            requested_at=now,
            start_by=now + timedelta(seconds=wait),
            requester="test",
        )


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


async def test_executes_records_and_answers_a_passing_run(rig: Rig) -> None:
    request = rig.request(argv=("-q",))
    result = await rig.instance.handle(request, delivery_count=2)
    assert (result.status, result.outcome, result.exit_code) == (Status.EXECUTED, Outcome.PASSED, 0)
    assert result.tested_tree == "wt1:a"
    assert result.output_tail == "ran\n"
    assert rig.store.answer(request.request_id) == result
    assert result.key is not None
    (record,) = rig.store.attempts(result.key)
    assert (record.delivery_count, record.pid, record.reusable) == (2, 7, True)
    (call,) = rig.executor.calls
    assert call["argv"] == rig.settings.command + ("-q",)
    assert call["bound"] == rig.settings.run_bound_seconds
    env = call["env"]
    assert env["PATH"] == "/bin" and env["VIBEY_HARNESS_RUN"] == str(result.run_id)


async def test_answered_request_is_returned_as_is(rig: Rig) -> None:
    request = rig.request()
    first = await rig.instance.handle(request)
    rig.digest.value = "wt1:changed"
    assert await rig.instance.handle(request) == first
    assert len(rig.executor.calls) == 1


async def test_identical_request_is_reused_without_executing(rig: Rig) -> None:
    first = await rig.instance.handle(rig.request())
    second = await rig.instance.handle(rig.request())
    assert (second.status, second.run_id, second.outcome) == (
        Status.REUSED,
        first.run_id,
        Outcome.PASSED,
    )
    assert second.recorded_at == first.recorded_at
    assert second.log_path == first.log_path
    assert len(rig.executor.calls) == 1


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"cwd": Path("/")}, "outside this instance's root"),
        ({"cwd": Path("/no/such/dir")}, "outside this instance's root"),
        ({"env": (("SECRET", "x"),)}, "does not accept: SECRET"),
        ({"command": ("rm",)}, "differs from this instance's configured command"),
    ],
)
async def test_unexecutable_requests_are_dead_lettered_without_the_lock(
    rig: Rig, change: dict[str, object], reason: str
) -> None:
    held = await rig.lock.acquire(timeout_seconds=0, holder={})
    assert held is not None
    try:
        request = rig.request(**change)  # type: ignore[arg-type]
        result = await rig.instance.handle(request)
    finally:
        held.release()
    assert (result.status, result.outcome, result.key) == (
        Status.EXECUTED,
        Outcome.UNEXECUTABLE,
        "unkeyed",
    )
    assert reason in result.detail
    (letter,) = rig.store.dead_letters()
    assert (letter.run_id, letter.record) == (result.run_id, None)
    assert rig.executor.calls == []


async def test_an_accepted_variable_reaches_the_child(rig: Rig) -> None:
    result = await rig.instance.handle(rig.request(env=(("VIBEY_TEST_X", "1"),)))
    assert result.outcome is Outcome.PASSED
    env = rig.executor.calls[0]["env"]
    assert env["VIBEY_TEST_X"] == "1"


async def test_reuse_finds_the_latest_of_several_attempts(rig: Rig) -> None:
    await rig.instance.handle(rig.request())
    rig.clock.advance(timedelta(seconds=1))
    latest = await rig.instance.handle(rig.request(fresh=True))
    reused = await rig.instance.handle(rig.request())
    assert (reused.status, reused.run_id) == (Status.REUSED, latest.run_id)


async def test_saturated_after_start_by(rig: Rig) -> None:
    held = await rig.lock.acquire(timeout_seconds=0, holder={})
    assert held is not None
    try:
        result = await rig.instance.handle(rig.request(wait=0))
    finally:
        held.release()
    assert (result.status, result.outcome) == (Status.SATURATED, None)
    assert result.detail == "the machine's test lock was not free before start_by"
    assert rig.executor.calls == []


async def _die_mid_run(rig: Rig, request: trr.TestRunRequest) -> None:
    """A recorder that dies: the attempt stays `running` and the lock is free."""
    rig.executor.release = asyncio.Event()
    running = asyncio.create_task(rig.instance.handle(request))
    while not rig.executor.calls:
        await asyncio.sleep(0.01)
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    rig.executor.release = None
    assert len(rig.store.running()) == 1


async def test_crash_sweep_dead_letters_and_answers_a_dead_recorders_attempt(rig: Rig) -> None:
    dead = rig.request()
    await _die_mid_run(rig, dead)
    (orphan,) = rig.store.running()
    rig.digest.value = "wt1:other"
    result = await rig.instance.handle(rig.request())
    assert result.outcome is Outcome.PASSED
    assert rig.store.running() == ()
    (letter,) = rig.store.dead_letters()
    assert (letter.run_id, letter.outcome) == (orphan.run_id, Outcome.CRASHED)
    assert letter.record is not None and letter.record.output_tail == "ran\n"
    answer = rig.store.answer(dead.request_id)
    assert answer is not None and answer.outcome is Outcome.CRASHED
    assert answer.detail == "the instance recording this run died before it finished"


async def test_redelivery_after_a_crash_is_answered_not_rerun(rig: Rig) -> None:
    dead = rig.request()
    await _die_mid_run(rig, dead)
    result = await rig.instance.handle(dead, delivery_count=1)
    assert result.outcome is Outcome.CRASHED
    assert len(rig.executor.calls) == 1


async def test_an_existing_answer_survives_the_crash_sweep(rig: Rig) -> None:
    dead = rig.request()
    await _die_mid_run(rig, dead)
    (orphan,) = rig.store.running()
    standing = dataclasses.replace(
        await fake.ScriptedHarnessInstance().handle(dead), detail="already answered"
    )
    rig.store.put_answer(standing)
    rig.digest.value = "wt1:other"
    await rig.instance.handle(rig.request())
    assert rig.store.answer(orphan.request_id) == standing
    assert orphan.run_id in {letter.run_id for letter in rig.store.dead_letters()}


async def test_parked_key_is_answered_and_a_grant_runs_it(rig: Rig) -> None:
    rig.executor.exit_code = 3
    first = await rig.instance.handle(rig.request())
    assert first.outcome is Outcome.CRASHED
    parked = await rig.instance.handle(rig.request())
    assert (parked.status, parked.run_id, parked.outcome, parked.exit_code) == (
        Status.PARKED,
        first.run_id,
        Outcome.CRASHED,
        3,
    )
    assert "requeue" in parked.detail
    rig.executor.exit_code = 0
    granted = await rig.instance.handle(rig.request(grant=True))
    assert (granted.status, granted.outcome) == (Status.EXECUTED, Outcome.PASSED)


async def test_timeout_is_a_dead_letter_with_evidence(rig: Rig) -> None:
    rig.executor.exit_code = -9
    rig.executor.timed_out = True
    rig.executor.detail = "exceeded the run bound of 1s"
    result = await rig.instance.handle(rig.request())
    assert result.outcome is Outcome.TIMED_OUT
    (letter,) = rig.store.dead_letters()
    assert letter.reason == "exceeded the run bound of 1s"
    assert letter.record is not None and letter.record.timed_out


async def test_an_unexecutable_command_is_recorded_as_such(rig: Rig) -> None:
    rig.executor.exit_code = None
    rig.executor.unexecutable = True
    result = await rig.instance.handle(rig.request())
    assert result.outcome is Outcome.UNEXECUTABLE
    assert rig.store.dead_letters()[0].reason == "unexecutable"


async def test_gates_run_only_after_a_clean_exit(rig: Rig) -> None:
    gates = (coverage_gate.CoverageGate("src/*", 100),)
    rig.executor.exit_code = 1
    failed = await rig.instance.handle(rig.request(gates=gates))
    assert (failed.outcome, rig.gates.calls, failed.gate_reports) == (Outcome.FAILED, 0, ())
    rig.executor.exit_code = 0
    rig.gates.passed = False
    rig.digest.value = "wt1:b"
    gated = await rig.instance.handle(rig.request(gates=gates))
    assert (gated.outcome, rig.gates.calls) == (Outcome.FAILED, 1)
    assert [r.passed for r in gated.gate_reports] == [False]


async def test_tree_changed_during_the_run_is_not_reusable(rig: Rig) -> None:
    rig.digest.queued = ["wt1:a", "wt1:changed"]
    first = await rig.instance.handle(rig.request())
    second = await rig.instance.handle(rig.request())
    assert second.status is Status.EXECUTED
    assert second.run_id != first.run_id


async def test_coverage_data_is_kept_and_restored_on_reuse(rig: Rig) -> None:
    first = await rig.instance.handle(rig.request(argv=("--cov",)))
    assert (rig.work / ".coverage").read_text() == "data"
    (rig.work / ".coverage").unlink()
    second = await rig.instance.handle(rig.request(argv=("--cov",)))
    assert (second.status, second.run_id) == (Status.REUSED, first.run_id)
    assert (rig.work / ".coverage").read_text() == "data"


async def test_a_coverage_run_that_wrote_no_data_restores_nothing(rig: Rig) -> None:
    rig.executor.coverage = False
    await rig.instance.handle(rig.request(argv=("--cov",)))
    again = await rig.instance.handle(rig.request(argv=("--cov",)))
    assert again.status is Status.REUSED
    assert not (rig.work / ".coverage").exists()


async def test_lock_fd_is_passed_to_the_child(rig: Rig) -> None:
    await rig.instance.handle(rig.request())
    fds = rig.executor.calls[0]["fds"]
    assert isinstance(fds, tuple) and len(fds) == 1 and fds[0] > 2


async def test_abandoned_is_returned_but_not_stored(rig: Rig) -> None:
    rig.executor.release = asyncio.Event()
    request = rig.request()
    running = asyncio.create_task(rig.instance.handle(request))
    while not rig.executor.calls:
        await asyncio.sleep(0.01)
    await rig.instance.abandon_current()
    result = await running
    assert result.outcome is Outcome.ABANDONED
    assert rig.executor.stopped == 1
    assert rig.store.answer(request.request_id) is None
    rig.executor.release = None
    assert (await rig.instance.handle(request)).outcome is Outcome.PASSED


async def test_a_decision_naming_an_unknown_attempt_is_an_error(rig: Rig) -> None:
    rig.instance = rig.build(reuse=Unheld())
    with pytest.raises(ValueError, match="does not hold"):
        await rig.instance.handle(rig.request())


async def test_scripted_instance_answers_abandons_and_fails_on_cue(rig: Rig) -> None:
    scripted = dataclasses.replace(
        await fake.ScriptedHarnessInstance().handle(rig.request()), detail="scripted"
    )
    instance = fake.ScriptedHarnessInstance((scripted,))
    request = rig.request()
    first = await instance.handle(request, delivery_count=3)
    assert (first.detail, first.request_id) == ("scripted", request.request_id)
    assert instance.handled == [(request, 3)] and instance.started.is_set()
    default = await instance.handle(request)
    assert (default.outcome, default.output_tail) == (Outcome.PASSED, "1 passed\n")
    instance.fail_next = RuntimeError("boom")
    with pytest.raises(RuntimeError, match="boom"):
        await instance.handle(request)
    assert (await instance.handle(request)).outcome is Outcome.PASSED

    blocking = fake.ScriptedHarnessInstance(block_until_abandoned=True)
    running = asyncio.create_task(blocking.handle(request))
    await blocking.started.wait()
    await blocking.abandon_current()
    assert (await running).outcome is Outcome.ABANDONED
    assert blocking.abandoned == 1


def test_instance_satisfies_its_interface(rig: Rig) -> None:
    for found in (rig.instance, fake.ScriptedHarnessInstance()):
        assert isinstance(found, harness_instance_interface.HarnessInstanceInterface)


# -- the same consumer behaviour on the in-memory fakes: no flock, git or file (#459) ----------


class FakeRig(Rig):
    def __init__(self, tmp_path: Path) -> None:
        super().__init__(tmp_path)
        self.store = harness_fakes.InMemoryTestRunStore(clock=self.clock.now)
        self.lock = harness_fakes.InMemoryMachineLock()
        self.digest = harness_fakes.ScriptedTreeDigest()
        self.executor = harness_fakes.ScriptedTestRunExecutor()
        self.gates = harness_fakes.ScriptedCoverageGates()
        self.keeper = harness_fakes.InMemoryCoverageDataKeeper()
        self.instance = self.build()


@pytest.fixture
def faked(tmp_path: Path) -> FakeRig:
    return FakeRig(tmp_path)


async def test_fakes_reuse_an_identical_request(faked: FakeRig) -> None:
    await faked.instance.handle(faked.request())
    again = await faked.instance.handle(faked.request())

    assert again.status is Status.REUSED and len(faked.executor.calls) == 1


async def test_fakes_park_a_key_whose_run_crashed(faked: FakeRig) -> None:
    faked.executor = harness_fakes.ScriptedTestRunExecutor(
        {faked.settings.command: harness_fakes.ScriptedRun(exit_code=3)}
    )
    faked.instance = faked.build()
    first = await faked.instance.handle(faked.request())
    again = await faked.instance.handle(faked.request())

    assert (again.status, again.run_id) == (Status.PARKED, first.run_id)


async def test_fakes_do_not_reuse_a_run_whose_tree_changed(faked: FakeRig) -> None:
    faked.digest = harness_fakes.ScriptedTreeDigest({str(faked.work): ["wt1:a", "wt1:b", "wt1:a"]})
    faked.instance = faked.build()
    await faked.instance.handle(faked.request())
    again = await faked.instance.handle(faked.request())

    assert again.status is Status.EXECUTED


async def test_fakes_answer_saturated_when_the_lock_stays_taken(faked: FakeRig) -> None:
    faked.lock.seize({"cwd": "/elsewhere"})
    result = await faked.instance.handle(faked.request(wait=0))

    assert result.status is Status.SATURATED and faked.executor.calls == []


async def test_fakes_do_not_start_a_run_abandoned_while_it_waited(faked: FakeRig) -> None:
    faked.lock.seize({"cwd": "/elsewhere"})
    request = faked.request()
    waiting = asyncio.create_task(faked.instance.handle(request))
    await asyncio.sleep(0.01)
    await faked.instance.abandon_current()
    faked.lock._release()
    result = await waiting

    assert result.outcome is Outcome.ABANDONED
    assert faked.executor.calls == [] and faked.store.answer(request.request_id) is None
    assert (await faked.instance.handle(request)).outcome is Outcome.PASSED


async def test_fakes_sweep_a_dead_recorders_attempt_quickly(faked: FakeRig) -> None:
    first = await faked.instance.handle(faked.request())
    held = faked.store.attempts(first.key or "")[0]
    dead = faked.store.begin(
        dataclasses.replace(
            held,
            run_id=uuid4(),
            request_id=uuid4(),
            attempt=0,
            outcome=None,
            finished_at=None,
            reusable=False,
        )
    )
    started = time.perf_counter()
    await faked.instance.handle(faked.request(fresh=True))

    assert time.perf_counter() - started < 0.1
    assert faked.store.running() == ()
    letter = faked.store.dead_letter_by_run(dead.run_id)
    assert letter is not None and letter.outcome is Outcome.CRASHED
