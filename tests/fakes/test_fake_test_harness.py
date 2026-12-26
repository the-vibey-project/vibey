# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The test harness's in-memory fakes keep the rules of the adapters they stand for (#459)."""

import asyncio
import dataclasses
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from uuid import uuid4

import pytest

from tests.fakes import harness_fakes as fakes
from tests.fakes import system
from vibey.domain.engine.models import dead_letter as dead_letters
from vibey.domain.engine.models import (
    dead_letter_answer,
    test_environment,
    test_outcome,
    test_run_result,
)
from vibey.domain.engine.models import test_selection as selection_model
from vibey.domain.engine.services import coverage_gate, test_run_record

Outcome = test_outcome.TestOutcome
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _record(**changes: object) -> test_run_record.TestRunRecord:
    record = test_run_record.TestRunRecord(
        run_id=uuid4(),
        request_id=uuid4(),
        key="a" * 64,
        attempt=0,
        cwd="/work",
        selection=selection_model.TestSelection(("pytest",), (), ()),
        environment=test_environment.TestEnvironment.from_values(
            python="p", distributions="0" * 64, database="unset", values=()
        ),
        requester="t@h:1",
        instance="t",
        pid=1,
        delivery_count=0,
        started_at=NOW,
        tree_before="wt1:a",
        load_before=None,
        log_path="memory:/logs/x.log",
    )
    return dataclasses.replace(record, **changes)


def _finish(record: test_run_record.TestRunRecord) -> test_run_record.TestRunRecord:
    return record.finish(
        outcome=Outcome.CRASHED,
        exit_code=None,
        timed_out=False,
        tree_after=None,
        finished_at=NOW,
        duration_seconds=None,
        load_after=None,
        output_tail="",
        gate_reports=(),
        detail="died",
        coverage_data=None,
    )


def _letter(record: test_run_record.TestRunRecord) -> dead_letters.DeadLetter:
    return dead_letters.DeadLetter(
        run_id=record.run_id,
        request_id=record.request_id,
        cwd=record.cwd,
        selection=record.selection,
        env_names=(),
        requester=record.requester,
        outcome=Outcome.CRASHED,
        reason="died",
        record=record,
        dead_lettered_at=NOW,
    )


async def test_lock_times_out_while_seized_and_reports_the_holder() -> None:
    lock = fakes.InMemoryMachineLock()
    assert lock.holder() is None
    lock.seize({"cwd": "/elsewhere"})

    assert await lock.acquire(timeout_seconds=0, holder={}) is None
    assert await lock.acquire(timeout_seconds=0.01, holder={}) is None
    holder = lock.holder()
    assert holder is not None and holder["cwd"] == "/elsewhere" and holder["alive"] is True


async def test_lock_is_free_again_after_release() -> None:
    lock = fakes.InMemoryMachineLock()
    hold = await lock.acquire(timeout_seconds=0, holder={"cwd": "/a"})
    assert hold is not None and hold.fd == -1
    hold.release()
    hold.release()

    assert lock.holder() is None
    again = await lock.acquire(timeout_seconds=1, holder={})
    assert again is not None


def test_store_claims_an_attempt_once_and_never_rewrites_a_terminal_one() -> None:
    store = fakes.InMemoryTestRunStore()
    store.ensure()
    first = store.begin(_record())
    second = store.begin(_record())
    assert (first.attempt, second.attempt) == (1, 2)
    assert [r.run_id for r in store.running()] == [first.run_id, second.run_id]

    with pytest.raises(ValueError, match="outcome is None"):
        store.finish(first)
    store.finish(_finish(first))
    with pytest.raises(ValueError, match="never rewritten"):
        store.finish(_finish(first))
    assert [r.run_id for r in store.running()] == [second.run_id]
    assert [a.attempt for a in store.attempts_as_recorded("a" * 64)] == [1, 2]
    assert store.attempts("b" * 64) == ()


def test_store_keeps_dead_letters_once_and_answers_them_separately() -> None:
    store = fakes.InMemoryTestRunStore()
    record = _finish(_record())
    letter = _letter(record)
    store.dead_letter(letter)
    store.dead_letter(dataclasses.replace(letter, reason="again"))
    assert store.dead_letter_by_run(record.run_id) == letter
    assert store.dead_letter_by_run(uuid4()) is None
    assert store.dead_letter_for_request(record.request_id) == letter
    assert store.dead_letter_for_request(uuid4()) is None
    answer = dead_letter_answer.DeadLetterAnswer(record.run_id, "me", NOW, uuid4())
    store.answer_dead_letter(answer)

    assert store.is_answered(record.run_id)
    assert store.dead_letters() == ()
    assert store.dead_letters(include_answered=True) == (letter,)
    with pytest.raises(ValueError, match="already answered"):
        store.answer_dead_letter(answer)


def test_store_prune_keeps_unanswered_dead_letters() -> None:
    clock = system.FakeClock()
    store = fakes.InMemoryTestRunStore(clock=clock.now)
    finished = store.begin(_record())
    store.finish(_finish(finished))
    running = store.begin(_record())
    store.data_dir(finished.run_id)
    store.data_dir(running.run_id)
    unanswered, answered = _finish(_record()), _finish(_record())
    store.dead_letter(_letter(unanswered))
    store.dead_letter(_letter(answered))
    store.answer_dead_letter(
        dead_letter_answer.DeadLetterAnswer(answered.run_id, "me", clock.now(), uuid4())
    )
    raw = store.put_malformed(b"?", message_id=None, reason="bad", received_at=clock.now())

    assert store.prune(older_than=clock.now() - timedelta(days=1)) == 0
    removed = store.prune(older_than=clock.now() + timedelta(seconds=1))

    # the terminal attempt, its data, and the answered letter with its answer
    assert removed == 4
    assert [r.run_id for r in store.attempts("a" * 64)] == [running.run_id]
    assert [letter.run_id for letter in store.dead_letters(include_answered=True)] == [
        unanswered.run_id
    ]
    assert store.malformed() == (raw,)


def test_store_keeps_requests_and_answers_and_names_memory_paths() -> None:
    clock = system.FakeClock()
    store = fakes.InMemoryTestRunStore(clock=clock.now)
    results = [
        test_run_result.TestRunResult(
            request_id=uuid4(),
            status=test_run_result.AnswerStatus.SATURATED,
            backend="local",
            run_id=None,
            key=None,
            outcome=None,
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
        for _ in range(2)
    ]
    for result in results:
        store.put_answer(result)
        clock.advance(timedelta(seconds=1))
    path = store.put_request("the request")

    assert store.take_request(path) == "the request"
    assert store.answer(results[0].request_id) == results[0]
    assert store.answer(uuid4()) is None
    assert store.recent_answers(1) == (results[1],)
    run = uuid4()
    for named in (path, store.log_path(run), store.supervisor_log_path(run), store.data_dir(run)):
        assert isinstance(named, PurePosixPath) and str(named).startswith("memory:")
    assert store.prune(older_than=clock.now() + timedelta(seconds=1)) == 4


async def test_tree_digest_scripts_a_change_during_the_run() -> None:
    digest = fakes.ScriptedTreeDigest({"/work": ["wt1:a", "wt1:b"]})

    seen = [await digest.digest(Path("/work")) for _ in range(3)]

    assert seen == ["wt1:a", "wt1:b", "wt1:b"]
    assert await digest.digest(Path("/other")) == digest.default
    assert digest.calls == [Path("/work")] * 3 + [Path("/other")]


async def test_executor_records_the_child_environment() -> None:
    executor = fakes.ScriptedTestRunExecutor(
        {("pytest", "-x"): fakes.ScriptedRun(exit_code=1, output=b"0123456789")}, tail_bytes=4
    )
    log = PurePosixPath("memory:/logs/1.log")

    ran = await executor.run(
        argv=("pytest", "-x"),
        cwd=Path("/work"),
        env={"A": "1"},
        bound_seconds=5,
        log_path=log,
        pass_fds=(3,),
    )

    assert (ran.exit_code, ran.output_tail, ran.unexecutable) == (1, "6789", False)
    assert executor.tail(log) == "6789"
    assert executor.tail(PurePosixPath("memory:/none")) == ""
    assert executor.calls[0].env == {"A": "1"} and executor.calls[0].argv == ("pytest", "-x")
    assert await executor.stop() is False


async def test_executor_scripts_a_spawn_failure_and_a_held_run() -> None:
    executor = fakes.ScriptedTestRunExecutor(
        {("nope",): fakes.ScriptedRun(spawn_error="no such file")}
    )
    log = PurePosixPath("memory:/logs/1.log")
    ran = await executor.run(argv=("nope",), cwd=Path("/"), env={}, bound_seconds=1, log_path=log)
    assert ran.unexecutable and ran.exit_code is None and "no such file" in ran.detail

    executor.hold()
    task = asyncio.create_task(
        executor.run(argv=("x",), cwd=Path("/"), env={}, bound_seconds=1, log_path=log)
    )
    await asyncio.sleep(0)
    assert await executor.stop() is True
    assert (await task).exit_code == 0


async def test_gates_keeper_probe_atomic_file_and_spawner() -> None:
    gates = fakes.ScriptedCoverageGates({"src/*": False})
    reports = await gates.check(
        cwd=Path("/w"),
        data_file=Path("/w/.coverage"),
        gates=(coverage_gate.CoverageGate("src/*", 100), coverage_gate.CoverageGate("t/*", 1)),
        env={},
    )
    assert [r.passed for r in reports] == [False, True] and gates.calls == 1

    keeper = fakes.InMemoryCoverageDataKeeper()
    kept = keeper.keep(data_file=Path("/d/.coverage"), keep_dir=Path("/d"))
    assert kept == Path("/d/coverage")
    assert keeper.restore(kept=kept, cwd=Path("/w")) is True
    assert keeper.restore(kept=None, cwd=Path("/w")) is False
    assert keeper.restored == [Path("/w")]
    silent = fakes.InMemoryCoverageDataKeeper(wrote_data=False)
    assert silent.keep(data_file=Path("/d/.coverage"), keep_dir=Path("/d")) is None

    probe = fakes.ScriptedEnvironmentProbe()
    environment, values = await probe.probe({"VIBEY_TEST_X": "1", "HOME": "/"})
    assert values == (("VIBEY_TEST_X", "1"),)
    assert environment.python == probe.python_identity()
    assert probe.distributions_digest() == "0" * 64
    assert await probe.database_version({}) == "unset"

    files = fakes.InMemoryAtomicFile()
    files.write(Path("/x"), b"1")
    files.write(Path("/x"), b"2")
    assert files.written == {Path("/x"): b"2"}


async def test_spawner_records_the_argv_env_and_cwd_and_starts_nothing() -> None:
    seen: list[Path] = []
    spawner = fakes.RecordingSupervisorSpawner(argv_prefix=("run",), on_spawn=seen.append)
    request_file = Path("/memory/requests/r.json")
    env = {"A": "1"}
    first = await spawner.spawn(
        request_file=request_file,
        config_path=Path("/memory/vibey.toml"),
        log_path=Path("/memory/logs/s.log"),
        env=env,
        cwd=Path("/memory"),
    )
    env["A"] = "2"
    second = await spawner.spawn(
        request_file=request_file,
        config_path=None,
        log_path=Path("/memory/logs/s.log"),
        env={},
        cwd=Path("/memory"),
    )
    assert second != first
    assert spawner.calls[0].argv == ("run", str(request_file), "--config", "/memory/vibey.toml")
    assert spawner.calls[0].env == {"A": "1"}
    assert spawner.calls[1].argv == ("run", str(request_file))
    assert seen == [request_file, request_file]
