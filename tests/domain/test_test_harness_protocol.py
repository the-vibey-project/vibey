# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The test harness's request and result messages and their strict codec (issue #446).

Modules are imported whole, never by name: their classes begin with `Test`, and pytest would try to
collect one imported into this namespace.
"""

import copy
import dataclasses
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from vibey.domain.engine.contracts.malformed_test_harness_message import MalformedTestHarnessMessage
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.domain.engine.services.interfaces.test_harness_codec_interface import (
    TestHarnessCodecInterface,
)
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

CODEC = TestHarnessCodec()
T0 = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
RID = UUID("11111111-1111-1111-1111-111111111111")
RUN = UUID("22222222-2222-2222-2222-222222222222")
ENV = (("VIBEY_TEST_DATABASE_URL", "postgresql://u@h/db"),)


def _environment(values: tuple[tuple[str, str], ...]) -> TestEnvironment:
    return TestEnvironment.from_values(
        python="cpython-3.12.7", distributions="dddd", database="17.2", values=list(values)
    )


def _request(**change: object) -> TestRunRequest:
    fields: dict[str, object] = {
        "request_id": RID,
        "cwd": "/abs/tree",
        "selection": TestSelection(
            ("uv", "run", "--no-sync", "pytest"),
            ("-q",),
            (CoverageGate("src/vibey/domain/*", 100),),
        ),
        "environment": _environment(ENV),
        "env": ENV,
        "fresh": False,
        "grant": False,
        "requested_at": T0,
        "start_by": T0 + timedelta(hours=1),
        "requester": "adam@laptop:4242",
    }
    return TestRunRequest(**{**fields, **change})  # type: ignore[arg-type]


def _result(**change: object) -> TestRunResult:
    fields: dict[str, object] = {
        "request_id": RID,
        "status": AnswerStatus.EXECUTED,
        "backend": "local",
        "run_id": RUN,
        "key": "kkkk",
        "outcome": TestOutcome.PASSED,
        "exit_code": 0,
        "flaky": False,
        "flaky_runs": (),
        "recorded_at": T0,
        "tested_tree": "wt1:abc",
        "output_tail": "ok",
        "gate_reports": (GateReport("src/vibey/domain/*", 100, True, 0, "100%"),),
        "detail": "",
        "log_path": "/logs/x.log",
    }
    return TestRunResult(**{**fields, **change})  # type: ignore[arg-type]


def _empty_result() -> TestRunResult:
    """Every optional field `None`, as a saturated answer carries them."""
    return _result(
        status=AnswerStatus.SATURATED,
        run_id=None,
        key=None,
        outcome=None,
        exit_code=None,
        recorded_at=None,
        tested_tree=None,
        gate_reports=(),
        log_path=None,
    )


def test_request_round_trip() -> None:
    bare = _request(fresh=True, grant=True, env=(), environment=_environment(()))
    for request in (_request(), bare):
        assert CODEC.from_bytes(CODEC.to_bytes(request)) == request
        assert CODEC.decode(CODEC.encode(request)) == request


def test_the_encoded_request_has_the_documented_shape() -> None:
    encoded = CODEC.encode(_request())
    assert encoded["schema"] == "vibey.test.request/1"
    assert encoded["request_id"] == str(RID)
    assert encoded["selection"] == {
        "command": ["uv", "run", "--no-sync", "pytest"],
        "argv": ["-q"],
        "gates": [{"include": "src/vibey/domain/*", "fail_under": 100}],
    }
    assert encoded["env"] == [["VIBEY_TEST_DATABASE_URL", "postgresql://u@h/db"]]
    assert encoded["requested_at"] == "2026-09-22T12:00:00+00:00"
    assert json.loads(CODEC.to_bytes(_request())) == encoded


@pytest.mark.parametrize(
    "result",
    [
        _result(),
        _result(status=AnswerStatus.REUSED, flaky=True, flaky_runs=("a", "b"), exit_code=1),
        _result(status=AnswerStatus.PARKED, key=None, outcome=None, exit_code=None),
        _empty_result(),
        _result(status=AnswerStatus.STILL_RUNNING, outcome=None, key=None, exit_code=None),
    ],
    ids=["executed", "reused", "parked", "saturated", "still_running"],
)
def test_result_round_trip_for_each_status(result: TestRunResult) -> None:
    assert CODEC.from_bytes(CODEC.to_bytes(result)) == result
    assert CODEC.decode(CODEC.encode(result)) == result


def test_the_encoded_result_carries_null_for_none() -> None:
    encoded = CODEC.encode(_empty_result())
    assert encoded["schema"] == "vibey.test.result/1"
    for key in ("run_id", "key", "outcome", "exit_code", "recorded_at", "tested_tree", "log_path"):
        assert encoded[key] is None
    full = CODEC.encode(_result())
    assert (full["status"], full["outcome"], full["run_id"]) == ("executed", "passed", str(RUN))
    assert full["gate_reports"] == [
        {
            "include": "src/vibey/domain/*",
            "fail_under": 100,
            "passed": True,
            "exit_code": 0,
            "output": "100%",
        }
    ]


def test_the_public_helpers_round_trip() -> None:
    request = _request()
    assert CODEC.decode_selection(CODEC.encode_selection(request.selection)) == request.selection
    environment = CODEC.decode_environment(CODEC.encode_environment(request.environment))
    assert environment == request.environment
    report = GateReport("a", 1, False, 2, "x")
    assert CODEC.decode_gate_report(CODEC.encode_gate_report(report)) == report


def _parent(raw: dict[str, object], path: str) -> dict[str, object]:
    node = raw
    for part in path.split(".")[:-1]:
        inner = node[part]
        assert isinstance(inner, dict)
        node = inner
    return node


def _set(raw: dict[str, object], path: str, value: object) -> dict[str, object]:
    out = copy.deepcopy(raw)
    _parent(out, path)[path.split(".")[-1]] = value
    return out


def _drop(raw: dict[str, object], path: str) -> dict[str, object]:
    out = copy.deepcopy(raw)
    del _parent(out, path)[path.split(".")[-1]]
    return out


_REQ = CODEC.encode(_request())
_RES = CODEC.encode(_result())
_REPORT = CODEC.encode_gate_report(GateReport("a", 1, True, 0, ""))

_MALFORMED: list[tuple[str, dict[str, object]]] = [
    ("unknown schema", _set(_REQ, "schema", "vibey.test.request/2")),
    ("missing schema", _drop(_REQ, "schema")),
    ("non-string schema", _set(_REQ, "schema", 7)),
    ("missing key", _drop(_REQ, "cwd")),
    ("missing result key", _drop(_RES, "backend")),
    ("extra top-level key", _set(_REQ, "smuggled", 1)),
    ("extra result key", _set(_RES, "smuggled", 1)),
    ("extra selection key", _set(_REQ, "selection.smuggled", 1)),
    (
        "extra gate key",
        _set(_REQ, "selection.gates", [{"include": "a", "fail_under": 1, "x": 2}]),
    ),
    ("extra environment key", _set(_REQ, "environment.smuggled", 1)),
    ("extra gate report key", _set(_RES, "gate_reports", [{**_REPORT, "x": 1}])),
    ("missing nested key", _drop(_REQ, "environment.python")),
    ("bool for int", _set(_RES, "exit_code", True)),
    (
        "bool for fail_under",
        _set(_REQ, "selection.gates", [{"include": "a", "fail_under": True}]),
    ),
    ("string for int", _set(_RES, "exit_code", "0")),
    ("int for bool", _set(_REQ, "fresh", 1)),
    ("int for string", _set(_REQ, "cwd", 5)),
    ("string for list", _set(_REQ, "selection.argv", "-q")),
    ("non-string list item", _set(_REQ, "selection.argv", [1])),
    ("object for env", _set(_REQ, "env", {"a": "b"})),
    ("bad env pair", _set(_REQ, "env", [["only-one"]])),
    ("non-string env pair", _set(_REQ, "env", [["a", 1]])),
    ("non-object selection", _set(_REQ, "selection", [])),
    ("non-object gate report", _set(_RES, "gate_reports", ["x"])),
    ("bad uuid", _set(_REQ, "request_id", "not-a-uuid")),
    ("bad run uuid", _set(_RES, "run_id", "nope")),
    ("bad status enum", _set(_RES, "status", "sideways")),
    ("bad outcome enum", _set(_RES, "outcome", "great")),
    ("naive datetime", _set(_REQ, "requested_at", "2026-09-22T12:00:00")),
    ("naive recorded_at", _set(_RES, "recorded_at", "2026-09-22T12:00:00")),
    ("bad datetime", _set(_REQ, "start_by", "yesterday")),
    ("constructor ValueError", _set(_REQ, "cwd", "relative/path")),
    (
        "digests do not match",
        _set(_REQ, "environment.env", [["VIBEY_TEST_DATABASE_URL", "0" * 64]]),
    ),
    ("inconsistent status", _set(_RES, "run_id", None)),
]


@pytest.mark.parametrize(
    "raw", [raw for _, raw in _MALFORMED], ids=[name for name, _ in _MALFORMED]
)
def test_decode_rejects_each_malformation(raw: dict[str, object]) -> None:
    with pytest.raises(MalformedTestHarnessMessage):
        CODEC.decode(raw)
    with pytest.raises(MalformedTestHarnessMessage):
        CODEC.from_bytes(json.dumps(raw).encode())


def test_a_constructor_error_is_chained_as_the_cause() -> None:
    with pytest.raises(MalformedTestHarnessMessage) as raised:
        CODEC.decode(_set(_REQ, "cwd", "relative"))
    assert isinstance(raised.value.__cause__, ValueError)
    assert "absolute" in str(raised.value)
    assert isinstance(raised.value, VibeyError)


def test_the_public_decoders_wrap_constructor_errors_too() -> None:
    with pytest.raises(MalformedTestHarnessMessage):
        CODEC.decode_selection({"command": [], "argv": [], "gates": []})
    unsorted = {
        "python": "p",
        "distributions": "d",
        "database": "db",
        "env": [["B", "x"], ["A", "y"]],
    }
    with pytest.raises(MalformedTestHarnessMessage):
        CODEC.decode_environment(unsorted)
    with pytest.raises(MalformedTestHarnessMessage):
        CODEC.decode_gate_report("not an object")


def test_request_digests_must_match_values() -> None:
    message = "the environment's digests do not match the request's values"
    with pytest.raises(ValueError, match=message):
        _request(env=(("VIBEY_TEST_DATABASE_URL", "something else"),))
    with pytest.raises(ValueError, match="digests"):
        _request(env=())


def test_request_cwd_must_be_absolute_and_start_by_not_before_requested_at() -> None:
    with pytest.raises(ValueError, match="absolute"):
        _request(cwd="tree")
    with pytest.raises(ValueError, match="start_by"):
        _request(start_by=T0 - timedelta(seconds=1))
    assert _request(start_by=T0).start_by == T0


def test_request_other_invariants() -> None:
    with pytest.raises(ValueError, match="requester"):
        _request(requester="")
    with pytest.raises(ValueError, match="requested_at"):
        _request(requested_at=datetime(2026, 9, 22, 12, 0))
    with pytest.raises(ValueError, match="start_by"):
        _request(start_by=datetime(2026, 9, 22, 13, 0))
    with pytest.raises(ValueError, match="strictly increasing"):
        _request(env=(("B", "1"), ("A", "2")), environment=_environment(()))
    assert dataclasses.is_dataclass(_request())


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"run_id": None}, "executed needs"),
        ({"key": None}, "executed needs"),
        ({"outcome": None}, "executed needs"),
        ({"status": AnswerStatus.REUSED, "run_id": None}, "reused needs"),
        ({"status": AnswerStatus.REUSED, "outcome": None}, "reused needs"),
        ({"status": AnswerStatus.PARKED, "run_id": None}, "parked needs run_id"),
        ({"status": AnswerStatus.SATURATED}, "saturated has no outcome"),
        ({"status": AnswerStatus.STILL_RUNNING}, "still_running has no outcome"),
        ({"backend": ""}, "backend"),
        ({"recorded_at": datetime(2026, 9, 22, 12, 0)}, "recorded_at"),
    ],
)
def test_result_status_consistency(change: dict[str, object], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        _result(**change)


def test_from_bytes_rejects_invalid_json_and_utf8() -> None:
    for data in (b"\xff\xfe", b"{not json", b"", b"[]", b"7", b"null", b'"text"'):
        with pytest.raises(MalformedTestHarnessMessage):
            CODEC.from_bytes(data)


def test_codec_satisfies_its_interface() -> None:
    assert isinstance(CODEC, TestHarnessCodecInterface)
    assert isinstance(TestHarnessProtocol.test_harness_codec(), TestHarnessCodecInterface)
