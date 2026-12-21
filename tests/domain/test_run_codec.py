# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Tests for the strict run-protocol codec (ADR-0046 section 3, issue #546)."""

from __future__ import annotations

import dataclasses
import re
from datetime import UTC, datetime
from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.route_candidate import RouteCandidate
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec

NOW = datetime(2026, 9, 22, 10, 0, tzinfo=UTC)
RUN_ID = UUID(int=1)

instants = st.datetimes(timezones=st.just(UTC))
texts = st.text(max_size=20)
names = st.text(min_size=1, max_size=20)
counts = st.integers(min_value=0, max_value=10**6)
seconds = st.floats(min_value=0, max_value=1e9, allow_nan=False, allow_infinity=False)
supersedes = st.builds(RunSupersede, key=names, attempt=counts)
candidates = st.builds(RouteCandidate, engine_id=names, weight=counts)
loops = st.sampled_from(Loop)

route_requests = st.builds(
    RouteRequest,
    route_id=st.uuids(),
    loop_id=loops,
    project_id=st.none() | st.uuids(),
    candidates=st.lists(candidates, max_size=4, unique_by=lambda c: c.engine_id).map(tuple),
    pin=st.none() | names,
    model_pin=st.none() | names,
    min_context=st.none() | st.integers(min_value=1, max_value=10**6),
    requested_at=instants,
    caller=names,
)
routed = st.builds(
    RunRouted,
    route_id=st.uuids(),
    loop_id=loops,
    status=st.just(RouteStatus.ROUTED),
    engine_id=names,
    seat=names,
    model=st.none() | names,
    switched=st.booleans(),
    reason=texts,
    routed_at=instants,
    route_ms=seconds,
    seat_depth=st.none() | counts,
    seat_oldest_wait_seconds=st.none() | seconds,
)
unrouted = st.builds(
    RunRouted,
    route_id=st.uuids(),
    loop_id=loops,
    status=st.sampled_from([RouteStatus.UNROUTABLE, RouteStatus.DEAD_LETTERED]),
    engine_id=st.none(),
    seat=st.none(),
    model=st.none() | names,
    switched=st.booleans(),
    reason=texts,
    routed_at=instants,
    route_ms=seconds,
    seat_depth=st.none() | counts,
    seat_oldest_wait_seconds=st.none() | seconds,
)
run_requests = st.builds(
    RunRequest,
    run_id=st.uuids(),
    loop_id=loops,
    engine_id=names,
    route_id=st.none() | st.uuids(),
    model_pin=st.none() | names,
    purpose=st.sampled_from(RunPurpose),
    args=st.lists(texts, max_size=4).map(tuple),
    cwd=texts.map(lambda path: "/" + path),
    run_dir=st.none() | texts,
    supersedes=st.none() | supersedes,
    deadline_seconds=st.integers(min_value=1, max_value=10**6),
    start_by=instants,
    capture_output=st.booleans(),
    requested_at=instants,
    caller=texts,
)
accepted = st.builds(
    RunAccepted,
    run_id=st.uuids(),
    loop_id=loops,
    engine_id=names,
    seat=names,
    model=st.none() | names,
    instance=texts,
    pid=st.none() | counts,
    started_at=instants,
    queued_seconds=seconds,
)
progress = st.builds(
    RunProgress, run_id=st.uuids(), seq=st.integers(min_value=1, max_value=10**6), line=texts
)
results = st.builds(
    RunResult,
    run_id=st.uuids(),
    status=st.sampled_from(RunStatus),
    exit_code=st.none() | st.integers(min_value=-255, max_value=255),
    meta_status=st.none() | texts,
    started_at=st.none() | instants,
    finished_at=instants,
    detail=texts,
    stdout=st.none() | texts,
    stderr=st.none() | texts,
    cached_at=st.none() | instants,
)
supersede_controls = st.builds(
    RunControl,
    run_id=st.none(),
    command=st.just(RunControlCommand.SUPERSEDE),
    text=st.none(),
    supersedes=supersedes,
)
run_controls = st.builds(
    RunControl,
    run_id=st.uuids(),
    command=st.sampled_from(
        [
            RunControlCommand.STOP,
            RunControlCommand.WIND_DOWN,
            RunControlCommand.PROMPT_NOW,
            RunControlCommand.PROMPT_AT_BREAK,
        ]
    ),
    text=names,
    supersedes=st.none(),
)
messages = st.one_of(
    route_requests,
    routed,
    unrouted,
    run_requests,
    accepted,
    progress,
    results,
    supersede_controls,
    run_controls,
)


def _result(**overrides: object) -> RunResult:
    base: dict[str, object] = {
        "run_id": RUN_ID,
        "status": RunStatus.EXITED,
        "exit_code": 0,
        "meta_status": None,
        "started_at": None,
        "finished_at": NOW,
        "detail": "",
        "stdout": None,
        "stderr": None,
        "cached_at": None,
    }
    return RunResult(**{**base, **overrides})  # type: ignore[arg-type]


def _request(**overrides: object) -> RunRequest:
    base: dict[str, object] = {
        "run_id": RUN_ID,
        "loop_id": Loop.PAIDLOOP,
        "engine_id": "claudeloop",
        "route_id": None,
        "model_pin": None,
        "purpose": RunPurpose.RUN,
        "args": ("run", "p.md"),
        "cwd": "/work",
        "run_dir": None,
        "supersedes": RunSupersede("job", 2),
        "deadline_seconds": 60,
        "start_by": NOW,
        "capture_output": True,
        "requested_at": NOW,
        "caller": "test",
    }
    return RunRequest(**{**base, **overrides})  # type: ignore[arg-type]


def _accepted() -> RunAccepted:
    return RunAccepted(
        run_id=RUN_ID,
        loop_id=Loop.PAIDLOOP,
        engine_id="claudeloop",
        seat="claudeloop",
        model=None,
        instance="i-1",
        pid=None,
        started_at=NOW,
        queued_seconds=1.0,
    )


def _keys_of(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, inner in value.items():
            found.add(key)
            found |= _keys_of(inner)
    elif isinstance(value, list):
        for item in value:
            found |= _keys_of(item)
    return found


@given(messages)
def test_every_message_round_trips(message: object) -> None:
    assert (
        RunProtocolCodec.run_codec().decode(RunProtocolCodec.run_codec().encode(message)) == message
    )  # type: ignore[arg-type]
    assert (
        RunProtocolCodec.run_codec().from_bytes(RunProtocolCodec.run_codec().to_bytes(message))
        == message
    )  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "message",
    [
        _result(),
        _request(),
        _accepted(),
        RunProgress(run_id=RUN_ID, seq=1, line="x"),
        RunRouted(
            route_id=RUN_ID,
            loop_id=Loop.PAIDLOOP,
            status=RouteStatus.UNROUTABLE,
            engine_id=None,
            seat=None,
            model=None,
            switched=False,
            reason="none eligible",
            routed_at=NOW,
            route_ms=0.0,
            seat_depth=None,
            seat_oldest_wait_seconds=None,
        ),
        RunControl(run_id=RUN_ID, command=RunControlCommand.STOP, text=None, supersedes=None),
    ],
    ids=lambda message: type(message).__name__,
)
def test_each_reply_and_request_round_trips_without_chance(message: object) -> None:
    """The property test above reaches a type only if it happens to generate one, so coverage
    of its decoder must not rest on it."""
    codec = RunProtocolCodec.run_codec()

    assert codec.decode(codec.encode(message)) == message  # type: ignore[arg-type]


def test_an_unknown_key_is_refused_without_chance() -> None:
    codec = RunProtocolCodec.run_codec()

    with pytest.raises(MalformedRunMessage, match=r"unknown key\(s\): extra"):
        codec.decode({**codec.encode(_result()), "extra": 1})


@given(messages)
def test_no_encoded_message_carries_a_forbidden_key(message: object) -> None:
    assert (
        not _keys_of(RunProtocolCodec.run_codec().encode(message)) & RunProtocolCodec.FORBIDDEN_KEYS
    )  # type: ignore[arg-type]


def test_encode_writes_json_types() -> None:
    raw = RunProtocolCodec.run_codec().encode(_result())
    assert raw["schema"] == "vibey.run.result/1"
    assert raw["run_id"] == "00000000-0000-0000-0000-000000000001"
    assert raw["status"] == "exited"
    assert raw["finished_at"] == "2026-09-22T10:00:00+00:00"
    assert set(raw) == {"schema", *(f.name for f in dataclasses.fields(RunResult))}
    route = RouteRequest(
        route_id=RUN_ID,
        loop_id=Loop.PAIDLOOP,
        project_id=None,
        candidates=(RouteCandidate("claudeloop", 1),),
        pin=None,
        model_pin=None,
        min_context=None,
        requested_at=NOW,
        caller="test",
    )
    assert RunProtocolCodec.run_codec().encode(route)["candidates"] == [
        {"engine_id": "claudeloop", "weight": 1}
    ]
    request = RunProtocolCodec.run_codec().encode(_request())
    assert request["supersedes"] == {"key": "job", "attempt": 2}
    assert request["args"] == ["run", "p.md"]


@pytest.mark.parametrize("key", sorted(RunProtocolCodec.FORBIDDEN_KEYS))
def test_decode_refuses_each_forbidden_key(key: str) -> None:
    with pytest.raises(MalformedRunMessage, match=rf"unknown key\(s\): {key}"):
        RunProtocolCodec.run_codec().decode(
            {**RunProtocolCodec.run_codec().encode(_result()), key: None}
        )


def test_decode_refuses_a_forbidden_key_inside_a_nested_object() -> None:
    raw = RunProtocolCodec.run_codec().encode(_request())
    raw["supersedes"] = {"key": "job", "attempt": 2, "resets_at": None}
    with pytest.raises(MalformedRunMessage, match=r"supersedes: unknown key\(s\): resets_at"):
        RunProtocolCodec.run_codec().decode(raw)
    route = {
        "schema": "vibey.run.route/1",
        "route_id": str(RUN_ID),
        "loop_id": "paidloop",
        "project_id": None,
        "candidates": [{"engine_id": "claudeloop", "weight": 1, "capacity": 3}],
        "pin": None,
        "model_pin": None,
        "min_context": None,
        "requested_at": NOW.isoformat(),
        "caller": "test",
    }
    with pytest.raises(MalformedRunMessage, match=r"candidates\[0\]: unknown key\(s\): capacity"):
        RunProtocolCodec.run_codec().decode(route)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"schema": "vibey.run.result/2"}, "unknown schema"),
        ({"exit_code": "0"}, "'exit_code' must be an integer"),
        ({"exit_code": True}, "'exit_code' must be an integer"),
        ({"detail": 5}, "'detail' must be a string"),
        ({"finished_at": "2026-09-22T10:05:00"}, "'finished_at' has no zone"),
        ({"finished_at": "yesterday"}, "'finished_at' is not an ISO-8601 time"),
        ({"run_id": "nope"}, "'run_id' is not a UUID"),
        ({"status": "finished"}, "'status' has no member 'finished'"),
    ],
)
def test_decode_refuses_each_malformation(change: dict[str, object], message: str) -> None:
    with pytest.raises(MalformedRunMessage, match=message):
        RunProtocolCodec.run_codec().decode(
            {**RunProtocolCodec.run_codec().encode(_result()), **change}
        )


def test_decode_refuses_missing_keys_and_bad_shapes() -> None:
    raw = dict(RunProtocolCodec.run_codec().encode(_result()))
    del raw["detail"]
    with pytest.raises(MalformedRunMessage, match=r"missing key\(s\): detail"):
        RunProtocolCodec.run_codec().decode(raw)
    with pytest.raises(MalformedRunMessage, match="unknown schema None"):
        RunProtocolCodec.run_codec().decode({})
    request = RunProtocolCodec.run_codec().encode(_request())
    cases: list[tuple[dict[str, object], str]] = [
        ({"cwd": "relative"}, "vibey.run.request/1: RunRequest.cwd must be absolute"),
        ({"args": ["run", 5]}, "'args' must be a list of strings"),
        ({"supersedes": "job"}, "'supersedes' must be an object"),
        ({"loop_id": "thirdloop"}, "'loop_id' has no member 'thirdloop'"),
        ({"capture_output": 1}, "'capture_output' must be true or false"),
    ]
    for change, message in cases:
        with pytest.raises(MalformedRunMessage, match=message):
            RunProtocolCodec.run_codec().decode({**request, **change})
    route = {
        "schema": "vibey.run.route/1",
        "route_id": str(RUN_ID),
        "loop_id": "paidloop",
        "project_id": None,
        "pin": None,
        "model_pin": None,
        "min_context": None,
        "requested_at": NOW.isoformat(),
        "caller": "test",
    }
    with pytest.raises(MalformedRunMessage, match=r"'candidates' must be a list"):
        RunProtocolCodec.run_codec().decode({**route, "candidates": {}})
    with pytest.raises(MalformedRunMessage, match=r"candidates\[0\] must be an object"):
        RunProtocolCodec.run_codec().decode({**route, "candidates": [1]})
    with pytest.raises(MalformedRunMessage, match="'queued_seconds' must be a number"):
        RunProtocolCodec.run_codec().decode(
            {**RunProtocolCodec.run_codec().encode(_accepted()), "queued_seconds": "1"}
        )


def test_from_bytes_refuses_non_messages() -> None:
    for body in (b"\xff", b"{", b"[]", b"null"):
        with pytest.raises(MalformedRunMessage):
            RunProtocolCodec.run_codec().from_bytes(body)
    body = (
        RunProtocolCodec.run_codec()
        .to_bytes(_accepted())
        .replace(b'"queued_seconds":1.0', b'"queued_seconds":NaN')
    )
    with pytest.raises(MalformedRunMessage, match="must be a finite number"):
        RunProtocolCodec.run_codec().from_bytes(body)


def test_to_bytes_is_canonical() -> None:
    body = RunProtocolCodec.run_codec().to_bytes(_result())
    assert body.startswith(b'{"cached_at":null,"detail":""')
    assert b'": "' not in body
    assert b", " not in body


def test_malformed_run_message_is_a_vibey_error() -> None:
    assert issubclass(MalformedRunMessage, VibeyError)


def test_the_codec_satisfies_its_interface() -> None:
    assert isinstance(RunProtocolCodec.run_codec(), RunProtocolCodecInterface)
    assert isinstance(RunProtocolCodec(), RunProtocolCodecInterface)
    assert re.fullmatch(
        r"vibey\.run\.[a-z]+/1", RunProtocolCodec.run_codec().encode(_result())["schema"]
    )  # type: ignore[arg-type]


def test_a_route_request_with_candidates_round_trips_without_hypothesis() -> None:
    # The property test reaches a non-empty candidate list only by chance, so the 100% floor
    # must not rest on it: this one is deterministic.
    route = RouteRequest(
        route_id=RUN_ID,
        loop_id=Loop.PAIDLOOP,
        project_id=None,
        candidates=(RouteCandidate("claudeloop", 2), RouteCandidate("codexloop", 1)),
        pin=None,
        model_pin=None,
        min_context=None,
        requested_at=NOW,
        caller="test",
    )
    assert RunProtocolCodec.run_codec().decode(RunProtocolCodec.run_codec().encode(route)) == route
    assert (
        RunProtocolCodec.run_codec().from_bytes(RunProtocolCodec.run_codec().to_bytes(route))
        == route
    )
