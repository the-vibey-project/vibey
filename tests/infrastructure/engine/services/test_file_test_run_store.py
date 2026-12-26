# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One store per machine for requests, answers, attempts and dead letters (#452, 8.e)."""

import json
import os
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from vibey.domain.engine.contracts import malformed_test_harness_message as malformed
from vibey.domain.engine.contracts import test_run_request as trr
from vibey.domain.engine.models import answer_status, test_environment, test_outcome
from vibey.domain.engine.models import dead_letter as dl
from vibey.domain.engine.models import dead_letter_answer as dla
from vibey.domain.engine.models import test_run_result as result_model
from vibey.domain.engine.models import test_selection as selection_model
from vibey.domain.engine.services import test_harness_codec, test_run_record_codec
from vibey.domain.engine.services import test_run_record as record_model
from vibey.infrastructure.engine.services import atomic_file, file_test_run_store
from vibey.infrastructure.engine.services.interfaces import (
    atomic_file_interface,
    file_test_run_store_interface,
    test_harness_run_store_interface,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)
KEY = "ab" + "0" * 62


class Build:
    """Requests, records and stores through the domain's own codecs."""

    def __init__(self, root: Path) -> None:
        self.root = root
        messages = test_harness_codec.TestHarnessCodec()
        self.records = test_run_record_codec.TestRunRecordCodec(messages)
        self.store = file_test_run_store.FileTestRunStore(
            root, messages=messages, records=self.records
        )
        self.store.ensure()

    def request(self) -> trr.TestRunRequest:
        return trr.TestRunRequest(
            request_id=uuid4(),
            cwd="/w",
            selection=selection_model.TestSelection(("pytest",), ()),
            environment=test_environment.TestEnvironment("p", "d", "unset", ()),
            env=(),
            fresh=False,
            grant=False,
            requested_at=NOW,
            start_by=NOW,
            requester="test",
        )

    def result(self, request_id: UUID | None = None) -> result_model.TestRunResult:
        return result_model.TestRunResult(
            request_id=request_id or uuid4(),
            status=answer_status.AnswerStatus.SATURATED,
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

    def record(self, key: str = KEY) -> record_model.TestRunRecord:
        request = self.request()
        return record_model.TestRunRecord(
            run_id=uuid4(),
            request_id=request.request_id,
            key=key,
            attempt=0,
            cwd=request.cwd,
            selection=request.selection,
            environment=request.environment,
            requester="test",
            instance="i",
            pid=1,
            delivery_count=0,
            started_at=NOW,
            tree_before="wt1:x",
            load_before=None,
            log_path="/l",
        )

    def finished(
        self,
        record: record_model.TestRunRecord,
        outcome: test_outcome.TestOutcome = test_outcome.TestOutcome.PASSED,
    ) -> record_model.TestRunRecord:
        return record.finish(
            outcome=outcome,
            exit_code=0,
            timed_out=False,
            tree_after="wt1:x",
            finished_at=NOW + timedelta(seconds=1),
            duration_seconds=1.0,
            load_after=None,
            output_tail="",
            gate_reports=(),
            detail="",
            coverage_data=None,
        )

    def letter(self, at: datetime = NOW) -> dl.DeadLetter:
        return dl.DeadLetter.from_request(
            self.request(),
            run_id=uuid4(),
            outcome=test_outcome.TestOutcome.CRASHED,
            reason="died",
            record=None,
            at=at,
        )

    def answer_for(self, run_id: UUID) -> dla.DeadLetterAnswer:
        return dla.DeadLetterAnswer(run_id, "operator", NOW, uuid4())

    def age(self, *paths: Path) -> None:
        old = (NOW - timedelta(days=30)).timestamp()
        for path in paths:
            os.utime(path, (old, old))


@pytest.fixture
def made(tmp_path: Path) -> Build:
    return Build(tmp_path / "state")


def test_request_round_trip_and_malformed_request(made: Build) -> None:
    request = made.request()
    path = made.store.put_request(request)
    assert path == made.root / "requests" / f"{request.request_id}.json"
    assert made.store.take_request(path) == request
    path.write_bytes(b"not json")
    with pytest.raises(malformed.MalformedTestHarnessMessage):
        made.store.take_request(path)
    made.store.put_answer(made.result(request.request_id))
    with pytest.raises(malformed.MalformedTestHarnessMessage):
        made.store.take_request(made.root / "answers" / f"{request.request_id}.json")


def test_answer_round_trip_and_recent_answers_order(made: Build) -> None:
    assert made.store.answer(uuid4()) is None
    results = [made.result() for _ in range(3)]
    for offset, result in enumerate(results):
        made.store.put_answer(result)
        path = made.root / "answers" / f"{result.request_id}.json"
        os.utime(path, (1000 + offset, 1000 + offset))
    assert made.store.answer(results[0].request_id) == results[0]
    assert made.store.recent_answers(2) == (results[2], results[1])


def test_recent_answers_skip_undecodable_files(made: Build) -> None:
    good = made.result()
    made.store.put_answer(good)
    (made.root / "answers" / "bad.json").write_bytes(b"{}")
    request_path = made.store.put_request(made.request())
    (made.root / "answers" / "req.json").write_bytes(request_path.read_bytes())
    assert made.store.recent_answers(10) == (good,)


def test_begin_numbers_attempts_per_key(made: Build) -> None:
    other = "cd" + "0" * 62
    assert [made.store.begin(made.record()).attempt for _ in range(3)] == [1, 2, 3]
    assert made.store.begin(made.record(other)).attempt == 1
    assert [r.attempt for r in made.store.attempts(KEY)] == [1, 2, 3]
    assert made.store.attempts("ef" + "0" * 62) == ()


def test_begin_survives_a_taken_number(made: Build) -> None:
    first = made.store.begin(made.record())
    directory = made.root / "runs" / KEY[:2] / KEY
    # A name the next number would take that the listing does not show as an attempt: the
    # race a second writer wins between the listing and the link.
    (directory / "000002.json").mkdir()
    taken = made.store.begin(made.record())
    assert (first.attempt, taken.attempt) == (1, 3)


def test_a_key_is_never_a_path(made: Build) -> None:
    with pytest.raises(ValueError, match="letters and digits"):
        made.store.attempts("../x")


def test_finish_requires_an_outcome_and_clears_running(made: Build) -> None:
    record = made.store.begin(made.record())
    assert made.store.running() == (record,)
    with pytest.raises(ValueError, match="terminal"):
        made.store.finish(record)
    made.store.finish(made.finished(record))
    assert made.store.running() == ()
    assert made.store.attempts(KEY)[0].outcome is test_outcome.TestOutcome.PASSED


def test_a_finished_attempt_is_never_rewritten(made: Build) -> None:
    record = made.store.begin(made.record())
    passed = made.finished(record)
    made.store.finish(passed)
    with pytest.raises(ValueError, match="never rewritten"):
        made.store.finish(made.finished(record, test_outcome.TestOutcome.FAILED))
    assert made.store.attempts(KEY) == (passed,)


def test_running_ignores_stale_and_broken_markers(made: Build) -> None:
    record = made.store.begin(made.record())
    marker = made.root / "running" / f"{record.run_id}.json"
    content = marker.read_bytes()
    made.store.finish(made.finished(record))
    marker.write_bytes(content)
    (made.root / "running" / "broken.json").write_bytes(b"nope")
    (made.root / "running" / "list.json").write_bytes(b"[1]")
    (made.root / "running" / "gone.json").write_text(json.dumps({"key": KEY, "attempt": 9}))
    assert made.store.running() == ()


def test_attempts_as_recorded_marks_answered_dead_letters(made: Build) -> None:
    record = made.store.begin(made.record())
    made.store.finish(made.finished(record, test_outcome.TestOutcome.CRASHED))
    assert made.store.attempts_as_recorded(KEY)[0].answered is False
    made.store.answer_dead_letter(made.answer_for(record.run_id))
    assert made.store.attempts_as_recorded(KEY)[0].answered is True


def test_an_attempt_file_holding_something_else_is_reported(made: Build) -> None:
    record = made.store.begin(made.record())
    path = made.root / "runs" / KEY[:2] / KEY / "000001.json"
    path.write_bytes(made.records.to_bytes(made.letter()))
    with pytest.raises(malformed.MalformedTestHarnessMessage):
        made.store.attempts(record.key)


def test_dead_letter_is_written_once(made: Build) -> None:
    letter = made.letter()
    made.store.dead_letter(letter)
    path = made.root / "dead" / f"{letter.run_id}.json"
    first = path.read_bytes()
    made.store.dead_letter(dl.DeadLetter(**{**_fields(letter), "reason": "other"}))
    assert path.read_bytes() == first


def _fields(letter: dl.DeadLetter) -> dict[str, object]:
    return {name: getattr(letter, name) for name in letter.__dataclass_fields__}


def test_dead_letter_lookup_by_run_and_by_request(made: Build) -> None:
    older = made.letter(NOW - timedelta(days=1))
    newer = made.letter()
    made.store.dead_letter(newer)
    made.store.dead_letter(older)
    assert made.store.dead_letter_by_run(older.run_id) == older
    assert made.store.dead_letter_by_run(uuid4()) is None
    assert made.store.dead_letter_for_request(newer.request_id) == newer
    assert made.store.dead_letter_for_request(uuid4()) is None
    assert made.store.dead_letters() == (older, newer)
    made.store.answer_dead_letter(made.answer_for(older.run_id))
    assert made.store.dead_letters() == (newer,)
    assert made.store.dead_letters(include_answered=True) == (older, newer)


def test_a_dead_letter_file_holding_something_else_is_reported(made: Build) -> None:
    (made.root / "dead" / "x.json").write_bytes(made.records.to_bytes(made.answer_for(uuid4())))
    with pytest.raises(malformed.MalformedTestHarnessMessage):
        made.store.dead_letters()


def test_answering_twice_raises(made: Build) -> None:
    run_id = uuid4()
    assert made.store.is_answered(run_id) is False
    made.store.answer_dead_letter(made.answer_for(run_id))
    assert made.store.is_answered(run_id) is True
    with pytest.raises(ValueError, match="already answered"):
        made.store.answer_dead_letter(made.answer_for(run_id))


def test_malformed_messages_are_kept(made: Build) -> None:
    path = made.store.put_malformed(b"\x00junk", message_id="m1", reason="bad", received_at=NOW)
    assert made.store.malformed() == (path,)
    assert path.read_bytes() == b"\x00junk"
    assert json.loads(path.with_suffix(".json").read_text()) == {
        "message_id": "m1",
        "reason": "bad",
        "received_at": NOW.isoformat(),
    }


def test_prune_keeps_unanswered_dead_letters_and_running_attempts(made: Build) -> None:
    store = made.store
    running = store.begin(made.record())
    done = store.begin(made.record())
    store.finish(made.finished(done))
    request_path = store.put_request(made.request())
    result = made.result()
    store.put_answer(result)
    for run_id in (running.run_id, done.run_id):
        store.log_path(run_id).write_bytes(b"log")
        (store.data_dir(run_id) / "coverage").write_bytes(b"c")
    kept, gone, orphan = made.letter(), made.letter(), made.letter()
    store.dead_letter(kept)
    store.dead_letter(gone)
    store.answer_dead_letter(made.answer_for(gone.run_id))
    store.answer_dead_letter(made.answer_for(orphan.run_id))
    broken = made.root / "runs" / KEY[:2] / KEY / "000009.json"
    broken.write_bytes(b"nope")
    bad = store.put_malformed(b"j", message_id=None, reason="bad", received_at=NOW)
    made.age(*(p for p in made.root.rglob("*") if p.name not in DIRECTORY_NAMES))
    fresh = made.result()
    store.put_answer(fresh)

    removed = store.prune(older_than=NOW)

    # done attempt, its log, its data, the request, the answer, the answered letter and its
    # answer, and the orphaned answer
    assert removed == 8
    assert [r.attempt for r in _readable(made)] == [1]
    assert broken.exists()
    assert store.log_path(running.run_id).exists()
    assert not store.log_path(done.run_id).exists()
    assert (made.root / "data" / str(running.run_id)).exists()
    assert not (made.root / "data" / str(done.run_id)).exists()
    assert not request_path.exists()
    assert store.answer(result.request_id) is None
    assert store.answer(fresh.request_id) == fresh
    assert store.dead_letters(include_answered=True) == (kept,)
    assert bad.exists()


DIRECTORY_NAMES = {
    "requests",
    "answers",
    "runs",
    "running",
    "logs",
    "data",
    "dead",
    "malformed",
}


def _readable(made: Build) -> list[record_model.TestRunRecord]:
    broken = made.root / "runs" / KEY[:2] / KEY / "000009.json"
    content = broken.read_bytes()
    broken.unlink()
    try:
        return list(made.store.attempts(KEY))
    finally:
        broken.write_bytes(content)


def test_file_modes(made: Build) -> None:
    store = made.store
    record = store.begin(made.record())
    store.finish(made.finished(record))
    store.put_request(made.request())
    store.put_answer(made.result())
    store.dead_letter(made.letter())
    store.put_malformed(b"j", message_id=None, reason="bad", received_at=NOW)
    store.data_dir(record.run_id)
    for path in (made.root, *made.root.rglob("*")):
        expected = 0o700 if path.is_dir() else 0o600
        assert stat.S_IMODE(path.stat().st_mode) == expected, path
    assert store.supervisor_log_path(record.request_id).name == (
        f"supervisor-{record.request_id}.log"
    )


def test_store_satisfies_its_interface(made: Build) -> None:
    assert isinstance(made.store, test_harness_run_store_interface.TestHarnessRunStoreInterface)
    assert isinstance(made.store, file_test_run_store_interface.FileTestRunStoreInterface)
    assert isinstance(atomic_file.AtomicFile(), atomic_file_interface.AtomicFileInterface)


def test_prune_keeps_a_dead_letter_answered_since_the_cutoff(made: Build) -> None:
    letter = made.letter()
    made.store.dead_letter(letter)
    made.age(made.root / "dead" / f"{letter.run_id}.json")
    made.store.answer_dead_letter(made.answer_for(letter.run_id))
    assert made.store.prune(older_than=NOW) == 0
    assert made.store.dead_letter_by_run(letter.run_id) == letter
