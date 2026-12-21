# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Test-run records, dead letters and their answers, with a strict codec (issue #447).

Modules are imported whole, never by name: their classes begin with `Test`, and pytest would try to
collect one imported into this namespace.
"""

import copy
import dataclasses
import itertools
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from vibey.domain.engine.contracts.malformed_test_harness_message import MalformedTestHarnessMessage
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.dead_letter import DeadLetter
from vibey.domain.engine.models.dead_letter_answer import DeadLetterAnswer
from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.machine_load import MachineLoad
from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.domain.engine.services.interfaces.test_run_record_codec_interface import (
    TestRunRecordCodecInterface,
)
from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol
from vibey.domain.engine.services.test_run_record import TestRunRecord
from vibey.domain.engine.services.test_run_record_codec import TestRunRecordCodec

CODEC = TestRunRecordCodec(TestHarnessProtocol.test_harness_codec())
T0 = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
T1 = T0 + timedelta(minutes=4)
RUN = UUID("22222222-2222-2222-2222-222222222222")
RID = UUID("11111111-1111-1111-1111-111111111111")
ENV = (("VIBEY_TEST_DATABASE_URL", "postgresql://user:secret@h/db"),)
LOAD = MachineLoad(0.5, 1.0, 1.5, 8)


def _selection(argv: tuple[str, ...] = ("-q",)) -> TestSelection:
    return TestSelection(("uv", "run", "pytest"), argv, (CoverageGate("a/*", 100),))


def _environment() -> TestEnvironment:
    return TestEnvironment.from_values(
        python="py", distributions="dd", database="17", values=list(ENV)
    )


def _running(**change: object) -> TestRunRecord:
    fields: dict[str, object] = {
        "run_id": RUN,
        "request_id": RID,
        "key": "k" * 8,
        "attempt": 1,
        "cwd": "/abs/tree",
        "selection": _selection(),
        "environment": _environment(),
        "requester": "adam@laptop:4242",
        "instance": "local-1",
        "pid": 4242,
        "delivery_count": 1,
        "started_at": T0,
        "tree_before": "wt1:abc",
        "load_before": LOAD,
        "log_path": "/logs/x.log",
    }
    return TestRunRecord(**{**fields, **change})  # type: ignore[arg-type]


def _finish(
    record: TestRunRecord, outcome: TestOutcome, *, tree_after: str | None = "wt1:abc"
) -> TestRunRecord:
    return record.finish(
        outcome=outcome,
        exit_code=0,
        timed_out=outcome is TestOutcome.TIMED_OUT,
        tree_after=tree_after,
        finished_at=T1,
        duration_seconds=240.0,
        load_after=MachineLoad(0.1, 0.2, 0.3, None),
        output_tail="ok",
        gate_reports=(GateReport("a/*", 100, True, 0, "100%"),),
        detail="d",
        coverage_data="cov",
    )


def _finished() -> TestRunRecord:
    return _finish(_running(), TestOutcome.PASSED)


def _request() -> TestRunRequest:
    return TestRunRequest(
        request_id=RID,
        cwd="/abs/tree",
        selection=_selection(),
        environment=_environment(),
        env=ENV,
        fresh=False,
        grant=False,
        requested_at=T0,
        start_by=T1,
        requester="adam@laptop:4242",
    )


def _dead_letter(record: TestRunRecord | None = None) -> DeadLetter:
    return DeadLetter.from_request(
        _request(),
        run_id=RUN,
        outcome=TestOutcome.CRASHED,
        reason="the supervisor died",
        record=record,
        at=T1,
    )


def _answer() -> DeadLetterAnswer:
    return DeadLetterAnswer(RUN, "adam", T1, UUID("33333333-3333-3333-3333-333333333333"))


@pytest.mark.parametrize(
    ("outcome", "tree_changed", "selection_reusable"),
    list(itertools.product(list(TestOutcome), [False, True], [False, True])),
)
def test_finish_computes_reusable(
    outcome: TestOutcome, tree_changed: bool, selection_reusable: bool
) -> None:
    selection = _selection() if selection_reusable else _selection(("-q", "--lf"))
    running = _running(selection=selection)
    done = _finish(running, outcome, tree_after="wt1:other" if tree_changed else "wt1:abc")
    assert done.reusable is (outcome.is_reusable() and not tree_changed and selection_reusable)
    assert done.outcome is outcome
    assert done.finished_at == T1
    assert running.outcome is None, "finish returns a copy"


def test_finishing_a_terminal_record_is_refused() -> None:
    with pytest.raises(ValueError, match="a terminal test-run record is never rewritten"):
        _finish(_finished(), TestOutcome.FAILED)


def test_a_missing_tree_after_is_never_reusable() -> None:
    assert _finish(_running(), TestOutcome.PASSED, tree_after=None).reusable is False


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"attempt": -1}, "attempt"),
        ({"started_at": datetime(2026, 9, 22, 12, 0)}, "started_at"),
        ({"finished_at": T1}, "running record"),
        ({"reusable": True}, "running record"),
        ({"outcome": TestOutcome.PASSED}, "needs finished_at"),
        (
            {"outcome": TestOutcome.PASSED, "finished_at": datetime(2026, 9, 22, 13, 0)},
            "finished_at",
        ),
        ({"outcome": TestOutcome.PASSED, "finished_at": T0 - timedelta(seconds=1)}, "before"),
        ({"outcome": TestOutcome.CRASHED, "finished_at": T1, "reusable": True}, "reusable"),
        (
            {
                "outcome": TestOutcome.PASSED,
                "finished_at": T1,
                "reusable": True,
                "tree_after": "other",
            },
            "reusable",
        ),
        (
            {
                "outcome": TestOutcome.PASSED,
                "finished_at": T1,
                "reusable": True,
                "tree_after": "wt1:abc",
                "selection": _selection(("--lf",)),
            },
            "reusable",
        ),
    ],
)
def test_record_invariants(change: dict[str, object], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        _running(**change)


def test_a_number_zero_record_is_allowed_and_a_valid_terminal_one_too() -> None:
    assert _running(attempt=0).attempt == 0
    ok = _running(outcome=TestOutcome.PASSED, finished_at=T0, reusable=True, tree_after="wt1:abc")
    assert ok.reusable is True


def test_as_attempt_carries_the_answered_flag() -> None:
    done = _finished()
    attempt = done.as_attempt()
    assert attempt == RecordedAttempt(str(RUN), 1, TestOutcome.PASSED, T1, True, False)
    assert done.as_attempt(answered=True).answered is True
    running = _running().as_attempt()
    assert (running.outcome, running.recorded_at, running.reusable) == (None, None, False)


def test_dead_letter_requires_a_dead_letter_outcome() -> None:
    for outcome in (TestOutcome.PASSED, TestOutcome.FAILED, TestOutcome.ABANDONED):
        with pytest.raises(ValueError, match="dead-letter outcome"):
            dataclasses.replace(_dead_letter(), outcome=outcome)
    for outcome in (TestOutcome.TIMED_OUT, TestOutcome.UNEXECUTABLE):
        assert dataclasses.replace(_dead_letter(), outcome=outcome).outcome is outcome
    with pytest.raises(ValueError, match="reason"):
        dataclasses.replace(_dead_letter(), reason="")
    with pytest.raises(ValueError, match="dead_lettered_at"):
        dataclasses.replace(_dead_letter(), dead_lettered_at=datetime(2026, 9, 22))


def test_an_answer_needs_an_aware_time() -> None:
    with pytest.raises(ValueError, match="answered_at"):
        dataclasses.replace(_answer(), answered_at=datetime(2026, 9, 22))


def test_dead_letter_from_request_keeps_env_names_only() -> None:
    letter = _dead_letter()
    assert letter.env_names == ("VIBEY_TEST_DATABASE_URL",)
    assert (letter.request_id, letter.cwd, letter.requester) == (
        RID,
        "/abs/tree",
        "adam@laptop:4242",
    )
    assert letter.selection == _selection()
    assert "secret" not in CODEC.to_bytes(letter).decode()
    assert "secret" not in repr(letter)


@pytest.mark.parametrize(
    "value",
    [
        _running(),
        _running(attempt=0, load_before=None),
        _finished(),
        _finish(_running(), TestOutcome.CRASHED, tree_after=None),
        _dead_letter(),
        _dead_letter(record=_finish(_running(), TestOutcome.TIMED_OUT)),
        _answer(),
    ],
    ids=[
        "running",
        "running unnumbered",
        "finished",
        "crashed",
        "dead letter",
        "dead letter with record",
        "answer",
    ],
)
def test_round_trips(value: TestRunRecord | DeadLetter | DeadLetterAnswer) -> None:
    assert CODEC.from_bytes(CODEC.to_bytes(value)) == value
    assert CODEC.decode(CODEC.encode(value)) == value


def test_the_encoded_shapes_carry_their_schema() -> None:
    assert CODEC.encode(_running())["schema"] == "vibey.test.record/1"
    assert CODEC.encode(_dead_letter())["schema"] == "vibey.test.dead_letter/1"
    assert CODEC.encode(_answer())["schema"] == "vibey.test.dead_letter_answer/1"
    record = CODEC.encode(_finished())
    assert record["load_before"] == {"load1": 0.5, "load5": 1.0, "load15": 1.5, "cpu_count": 8}
    assert record["load_after"] == {"load1": 0.1, "load5": 0.2, "load15": 0.3, "cpu_count": None}
    assert CODEC.encode(_running(load_before=None))["load_before"] is None
    assert json.loads(CODEC.to_bytes(_finished())) == record


def test_an_integer_duration_reads_back_as_a_float() -> None:
    raw = _set(CODEC.encode(_finished()), "duration_seconds", 240)
    decoded = CODEC.decode(raw)
    assert isinstance(decoded, TestRunRecord)
    assert decoded.duration_seconds == 240.0


def _set(raw: dict[str, object], path: str, value: object) -> dict[str, object]:
    out = copy.deepcopy(raw)
    node = out
    *parents, last = path.split(".")
    for part in parents:
        inner = node[part]
        assert isinstance(inner, dict)
        node = inner
    node[last] = value
    return out


def _drop(raw: dict[str, object], path: str) -> dict[str, object]:
    out = copy.deepcopy(raw)
    node = out
    *parents, last = path.split(".")
    for part in parents:
        inner = node[part]
        assert isinstance(inner, dict)
        node = inner
    del node[last]
    return out


_REC = CODEC.encode(_finished())
_LETTER = CODEC.encode(_dead_letter(record=_finished()))
_ANS = CODEC.encode(_answer())

_MALFORMED: list[tuple[str, dict[str, object]]] = [
    ("unknown schema", _set(_REC, "schema", "vibey.test.record/2")),
    ("non-string schema", _set(_REC, "schema", 5)),
    ("missing schema", _drop(_REC, "schema")),
    ("extra record key", _set(_REC, "smuggled", 1)),
    ("missing record key", _drop(_REC, "key")),
    ("extra letter key", _set(_LETTER, "smuggled", 1)),
    ("missing letter key", _drop(_LETTER, "reason")),
    ("extra answer key", _set(_ANS, "smuggled", 1)),
    ("missing answer key", _drop(_ANS, "answered_by")),
    ("extra nested selection key", _set(_REC, "selection.smuggled", 1)),
    ("extra nested environment key", _set(_REC, "environment.smuggled", 1)),
    ("extra nested record key", _set(_LETTER, "record.smuggled", 1)),
    ("missing nested record key", _drop(_LETTER, "record.pid")),
    ("nested record wrong schema", _set(_LETTER, "record.schema", "vibey.test.dead_letter/1")),
    ("nested record not an object", _set(_LETTER, "record", [])),
    ("extra load key", _set(_REC, "load_before.smuggled", 1)),
    ("missing load key", _drop(_REC, "load_before.load1")),
    ("load not an object", _set(_REC, "load_before", 1.0)),
    ("string load", _set(_REC, "load_before.load1", "0.5")),
    ("bool cpu_count", _set(_REC, "load_before.cpu_count", True)),
    ("negative load", _set(_REC, "load_before.load1", -1.0)),
    ("extra gate report key", _set(_REC, "gate_reports", [{"x": 1}])),
    ("gate reports not a list", _set(_REC, "gate_reports", {})),
    ("bool for int", _set(_REC, "pid", True)),
    ("string for int", _set(_REC, "pid", "4242")),
    ("bool for number", _set(_REC, "duration_seconds", True)),
    ("string for number", _set(_REC, "duration_seconds", "1")),
    ("int for bool", _set(_REC, "timed_out", 0)),
    ("int for string", _set(_REC, "key", 7)),
    ("strings not a list", _set(_LETTER, "env_names", "A")),
    ("non-string env name", _set(_LETTER, "env_names", [1])),
    ("bad uuid", _set(_REC, "run_id", "nope")),
    ("bad outcome", _set(_REC, "outcome", "great")),
    ("bad letter outcome", _set(_LETTER, "outcome", "passed")),
    ("naive time", _set(_REC, "started_at", "2026-09-22T12:00:00")),
    ("bad time", _set(_REC, "finished_at", "yesterday")),
    ("invariant violated", _set(_REC, "finished_at", "2026-09-22T11:00:00+00:00")),
    ("empty reason", _set(_LETTER, "reason", "")),
]


@pytest.mark.parametrize(
    "raw", [raw for _, raw in _MALFORMED], ids=[name for name, _ in _MALFORMED]
)
def test_decode_rejects_extra_and_missing_keys_and_every_other_malformation(
    raw: dict[str, object],
) -> None:
    with pytest.raises(MalformedTestHarnessMessage):
        CODEC.decode(raw)
    with pytest.raises(MalformedTestHarnessMessage):
        CODEC.from_bytes(json.dumps(raw).encode())


def test_decode_rejects_extra_and_missing_keys() -> None:
    with pytest.raises(MalformedTestHarnessMessage, match="unknown key"):
        CODEC.decode(_set(_ANS, "smuggled", 1))
    with pytest.raises(MalformedTestHarnessMessage, match="missing key"):
        CODEC.decode(_drop(_ANS, "answered_at"))


def test_a_constructor_error_is_chained_as_the_cause() -> None:
    with pytest.raises(MalformedTestHarnessMessage) as raised:
        CODEC.decode(_set(_REC, "finished_at", "2026-09-22T11:00:00+00:00"))
    assert isinstance(raised.value.__cause__, ValueError)


def test_from_bytes_rejects_invalid_json_utf8_and_non_objects() -> None:
    for data in (b"\xff\xfe", b"{not json", b"", b"[]", b"7", b"null"):
        with pytest.raises(MalformedTestHarnessMessage):
            CODEC.from_bytes(data)


def test_codec_satisfies_its_interface() -> None:
    assert isinstance(CODEC, TestRunRecordCodecInterface)
    assert isinstance(TestRunRecord.test_run_record_codec(), TestRunRecordCodecInterface)
