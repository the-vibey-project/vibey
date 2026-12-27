# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface wire protocol and its strict codec (ADR-0047 section 5, issue #908)."""

import copy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_dead_letter import SurfaceDeadLetter
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surface_reply import SurfaceReply
from vibey.domain.engine.services.interfaces.surface_protocol_codec_interface import (
    SurfaceProtocolCodecInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_protocol import SurfaceProtocol
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec

T0 = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
PID = UUID(int=1)
JID = UUID(int=2)
CODEC = SurfaceProtocolCodec()

_OPERATIONS = [
    (surface, spec.operation)
    for surface in SurfaceName
    for spec in SurfaceCatalogue.catalogue().for_surface(surface)
] + [(SurfaceName.CACHE, "_ping")]

_json = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(-(2**53), 2**53)
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(max_size=20),
    lambda children: (
        st.lists(children, max_size=3) | st.dictionaries(st.text(max_size=8), children, max_size=3)
    ),
    max_leaves=8,
)
_objects = st.dictionaries(st.text(max_size=8), _json, max_size=4)
_ids = st.from_regex(r"[A-Za-z0-9._:-]{1,40}", fullmatch=True)
_instants = st.datetimes(
    min_value=datetime(2000, 1, 1),
    max_value=datetime(2100, 1, 1),
    timezones=st.sampled_from([UTC, UTC]) | st.timezones(),
)
_details = st.text(max_size=50)
_instances = st.text(min_size=1, max_size=20)


def _request(**overrides: object) -> SurfaceRequest:
    base: dict[str, object] = {
        "request_id": "req-1",
        "op_id": "op-1",
        "surface": SurfaceName.CACHE,
        "operation": "_ping",
        "args": {},
        "requested_at": T0,
        "start_by": T0 + timedelta(seconds=30),
        "caller": SurfaceCaller("worker-1", PID, JID),
        "grant": False,
    }
    return SurfaceRequest(**{**base, **overrides})  # type: ignore[arg-type]


def _reply(**overrides: object) -> SurfaceReply:
    base: dict[str, object] = {
        "request_id": "req-1",
        "op_id": "op-1",
        "status": ReplyStatus.OK,
        "result": {"a": [1, None]},
        "detail": "",
        "replayed": False,
        "instance": "lane-1",
        "finished_at": T0,
    }
    return SurfaceReply(**{**base, **overrides})  # type: ignore[arg-type]


def _dead(**overrides: object) -> SurfaceDeadLetter:
    base: dict[str, object] = {
        "surface": SurfaceName.FILES,
        "operation": "_ping",
        "op_id": "op-1",
        "request_id": "req-1",
        "reason": DeadLetterReason.FAILED,
        "detail": "boom",
        "attempts": 3,
        "delivery_count": 4,
        "instance": "lane-1",
        "dead_lettered_at": T0,
        "request": {"k": 1},
        "retained": True,
    }
    return SurfaceDeadLetter(**{**base, **overrides})  # type: ignore[arg-type]


@st.composite
def _requests(draw: st.DrawFn) -> SurfaceRequest:
    surface, operation = draw(st.sampled_from(_OPERATIONS))
    requested = draw(_instants)
    project = draw(st.none() | st.uuids())
    job = draw(st.uuids()) if project is not None and draw(st.booleans()) else None
    return SurfaceRequest(
        request_id=draw(_ids),
        op_id=draw(_ids),
        surface=surface,
        operation=operation,
        args=draw(_objects),
        requested_at=requested,
        start_by=requested + timedelta(seconds=draw(st.integers(0, 10_000))),
        caller=SurfaceCaller(draw(st.text(min_size=1, max_size=10)), project, job),
        grant=draw(st.booleans()),
    )


@st.composite
def _replies(draw: st.DrawFn) -> SurfaceReply:
    return SurfaceReply(
        request_id=draw(_ids),
        op_id=draw(_ids),
        status=draw(st.sampled_from(ReplyStatus)),
        result=draw(_json),
        detail=draw(_details),
        replayed=draw(st.booleans()),
        instance=draw(_instances),
        finished_at=draw(_instants),
    )


@st.composite
def _deads(draw: st.DrawFn) -> SurfaceDeadLetter:
    surface, operation = draw(st.sampled_from(_OPERATIONS))
    return SurfaceDeadLetter(
        surface=surface,
        operation=operation,
        op_id=draw(_ids),
        request_id=draw(_ids),
        reason=draw(st.sampled_from(DeadLetterReason)),
        detail=draw(_details),
        attempts=draw(st.integers(0, 50)),
        delivery_count=draw(st.integers(0, 50)),
        instance=draw(_instances),
        dead_lettered_at=draw(_instants),
        request=draw(_objects),
        retained=draw(st.booleans()),
    )


@given(_requests())
def test_request_round_trip_property(request: SurfaceRequest) -> None:
    assert CODEC.decode_request(CODEC.encode_request(request)) == request
    assert CODEC.request_from_bytes(CODEC.request_to_bytes(request)) == request


@given(_replies())
def test_reply_round_trip_property(reply: SurfaceReply) -> None:
    assert CODEC.decode_reply(CODEC.encode_reply(reply)) == reply
    assert CODEC.reply_from_bytes(CODEC.reply_to_bytes(reply)) == reply


@given(_deads())
def test_dead_letter_round_trip_property(dead: SurfaceDeadLetter) -> None:
    assert CODEC.decode_dead(CODEC.encode_dead(dead)) == dead
    assert CODEC.dead_from_bytes(CODEC.dead_to_bytes(dead)) == dead


def test_each_message_round_trips_without_hypothesis() -> None:
    request = _request(caller=SurfaceCaller("worker-1"), grant=True)
    assert CODEC.decode_request(CODEC.encode_request(request)) == request
    assert CODEC.request_from_bytes(CODEC.request_to_bytes(_request())) == _request()
    assert CODEC.reply_from_bytes(CODEC.reply_to_bytes(_reply())) == _reply()
    assert CODEC.dead_from_bytes(CODEC.dead_to_bytes(_dead())) == _dead()
    assert CODEC.decode_reply(CODEC.encode_reply(_reply(result=None))) == _reply(result=None)


def _mutated(encoded: dict[str, object], path: tuple[str, ...], value: object) -> dict[str, object]:
    copied = copy.deepcopy(encoded)
    node: dict[str, object] = copied
    for key in path[:-1]:
        inner = node[key]
        assert isinstance(inner, dict)
        node = inner
    node[path[-1]] = value
    return copied


def _without(encoded: dict[str, object], path: tuple[str, ...]) -> dict[str, object]:
    copied = copy.deepcopy(encoded)
    node: dict[str, object] = copied
    for key in path[:-1]:
        inner = node[key]
        assert isinstance(inner, dict)
        node = inner
    del node[path[-1]]
    return copied


REQUEST = CODEC.encode_request(_request())
REPLY = CODEC.encode_reply(_reply())
DEAD = CODEC.encode_dead(_dead())
NAIVE = "2026-12-20T12:00:00"

_BAD_REQUESTS: list[tuple[str, dict[str, object]]] = [
    ("wrong schema", _mutated(REQUEST, ("schema",), "vibey.surface.request/2")),
    ("missing schema", _without(REQUEST, ("schema",))),
    ("a reply's schema", _mutated(REQUEST, ("schema",), "vibey.surface.reply/1")),
    ("missing key", _without(REQUEST, ("op_id",))),
    ("extra key", _mutated(REQUEST, ("extra",), 1)),
    ("extra resets_at", _mutated(REQUEST, ("resets_at",), "2026-12-20T12:00:00+00:00")),
    ("missing caller key", _without(REQUEST, ("caller", "job_id"))),
    ("extra caller key", _mutated(REQUEST, ("caller", "host"), "x")),
    ("caller not an object", _mutated(REQUEST, ("caller",), "worker")),
    ("wrong type", _mutated(REQUEST, ("op_id",), 7)),
    ("int where bool", _mutated(REQUEST, ("grant",), 1)),
    ("naive requested_at", _mutated(REQUEST, ("requested_at",), NAIVE)),
    ("unparseable start_by", _mutated(REQUEST, ("start_by",), "tomorrow")),
    ("unknown surface", _mutated(REQUEST, ("surface",), "nope")),
    ("the bus", _mutated(REQUEST, ("surface",), "bus")),
    ("unknown operation", _mutated(REQUEST, ("operation",), "nope")),
    ("id with a space", _mutated(REQUEST, ("request_id",), "a b")),
    ("empty id", _mutated(REQUEST, ("op_id",), "")),
    ("overlong id", _mutated(REQUEST, ("op_id",), "a" * 201)),
    ("bad project uuid", _mutated(REQUEST, ("caller", "project_id"), "not-a-uuid")),
    ("non-string uuid", _mutated(REQUEST, ("caller", "job_id"), 5)),
    ("args a list", _mutated(REQUEST, ("args",), [1])),
    ("start_by before requested_at", _mutated(REQUEST, ("start_by",), "2026-12-20T11:00:00+00:00")),
    ("empty process", _mutated(REQUEST, ("caller", "process"), "")),
    (
        "job without project",
        _mutated(_mutated(REQUEST, ("caller", "project_id"), None), ("caller", "job_id"), str(JID)),
    ),
]

_BAD_REPLIES: list[tuple[str, dict[str, object]]] = [
    ("missing result", _without(REPLY, ("result",))),
    ("extra capacity", _mutated(REPLY, ("capacity",), "x")),
    ("extra success", _mutated(REPLY, ("success",), True)),
    ("unknown status", _mutated(REPLY, ("status",), "done")),
    ("detail too long", _mutated(REPLY, ("detail",), "x" * (SurfaceProtocol.DETAIL_MAX + 1))),
    ("empty instance", _mutated(REPLY, ("instance",), "")),
    ("naive finished_at", _mutated(REPLY, ("finished_at",), NAIVE)),
    ("bool where str", _mutated(REPLY, ("instance",), True)),
    ("str where bool", _mutated(REPLY, ("replayed",), "false")),
]

_BAD_DEADS: list[tuple[str, dict[str, object]]] = [
    ("wrong schema", _mutated(DEAD, ("schema",), "vibey.surface.dead/9")),
    ("bool where int", _mutated(DEAD, ("attempts",), True)),
    ("negative attempts", _mutated(DEAD, ("attempts",), -1)),
    ("negative deliveries", _mutated(DEAD, ("delivery_count",), -1)),
    ("unknown reason", _mutated(DEAD, ("reason",), "because")),
    ("unknown operation", _mutated(DEAD, ("operation",), "nope")),
    ("request not an object", _mutated(DEAD, ("request",), "x")),
    ("request with non-string keys", _mutated(DEAD, ("request",), {1: "a"})),
    ("extra key", _mutated(DEAD, ("resets_at",), "x")),
    ("naive time", _mutated(DEAD, ("dead_lettered_at",), NAIVE)),
    ("retained not a bool", _mutated(DEAD, ("retained",), 0)),
]


@pytest.mark.parametrize(("name", "raw"), _BAD_REQUESTS, ids=[n for n, _ in _BAD_REQUESTS])
def test_decode_rejects_each_request_malformation(name: str, raw: dict[str, object]) -> None:
    with pytest.raises(MalformedSurfaceMessage):
        CODEC.decode_request(raw)


@pytest.mark.parametrize(("name", "raw"), _BAD_REPLIES, ids=[n for n, _ in _BAD_REPLIES])
def test_decode_rejects_each_reply_malformation(name: str, raw: dict[str, object]) -> None:
    with pytest.raises(MalformedSurfaceMessage):
        CODEC.decode_reply(raw)


@pytest.mark.parametrize(("name", "raw"), _BAD_DEADS, ids=[n for n, _ in _BAD_DEADS])
def test_decode_rejects_each_dead_letter_malformation(name: str, raw: dict[str, object]) -> None:
    with pytest.raises(MalformedSurfaceMessage):
        CODEC.decode_dead(raw)


def test_an_extra_resets_at_key_is_refused() -> None:
    with pytest.raises(MalformedSurfaceMessage, match="resets_at"):
        CODEC.decode_request(_mutated(REQUEST, ("resets_at",), "x"))


def test_the_bus_and_unknown_operations_are_refused() -> None:
    with pytest.raises(MalformedSurfaceMessage, match="bus"):
        CODEC.decode_request(_mutated(REQUEST, ("surface",), "bus"))
    with pytest.raises(MalformedSurfaceMessage, match="nope"):
        CODEC.decode_request(
            _mutated(_mutated(REQUEST, ("surface",), "cache"), ("operation",), "nope")
        )
    ping = _mutated(_mutated(REQUEST, ("surface",), "cache"), ("operation",), "_ping")
    assert CODEC.decode_request(ping).operation == "_ping"


def test_bytes_are_stable_and_bad_bytes_are_malformed() -> None:
    body = CODEC.reply_to_bytes(_reply(result=None))
    assert body == (
        b'{"detail":"","finished_at":"2026-12-20T12:00:00+00:00","instance":"lane-1",'
        b'"op_id":"op-1","replayed":false,"request_id":"req-1","result":null,'
        b'"schema":"vibey.surface.reply/1","status":"ok"}'
    )
    for bad in (b"\xff\xfe", b"{not json", b"[1, 2]", b"7"):
        with pytest.raises(MalformedSurfaceMessage):
            CODEC.request_from_bytes(bad)
        with pytest.raises(MalformedSurfaceMessage):
            CODEC.reply_from_bytes(bad)
        with pytest.raises(MalformedSurfaceMessage):
            CODEC.dead_from_bytes(bad)


def test_dataclasses_validate_their_fields() -> None:
    with pytest.raises(ValueError, match="process"):
        SurfaceCaller("")
    with pytest.raises(ValueError, match="project_id"):
        SurfaceCaller("w", None, JID)
    with pytest.raises(ValueError, match="request_id"):
        _request(request_id="a b")
    with pytest.raises(ValueError, match="op_id"):
        _request(op_id="")
    with pytest.raises(ValueError, match="requested_at"):
        _request(requested_at=datetime(2026, 12, 20))
    with pytest.raises(ValueError, match="start_by must not"):
        _request(start_by=T0 - timedelta(seconds=1))
    with pytest.raises(ValueError, match="start_by must be timezone"):
        _request(start_by=datetime(2026, 12, 21))
    assert _request(start_by=T0).start_by == T0
    with pytest.raises(ValueError, match="detail"):
        _reply(detail="x" * (SurfaceProtocol.DETAIL_MAX + 1))
    assert len(_reply(detail="x" * SurfaceProtocol.DETAIL_MAX).detail) == SurfaceProtocol.DETAIL_MAX
    with pytest.raises(ValueError, match="instance"):
        _reply(instance="")
    with pytest.raises(ValueError, match="finished_at"):
        _reply(finished_at=datetime(2026, 12, 20))
    with pytest.raises(ValueError, match="attempts"):
        _dead(attempts=-1)
    with pytest.raises(ValueError, match="delivery_count"):
        _dead(delivery_count=-1)
    assert _dead(attempts=0, delivery_count=0).attempts == 0
    with pytest.raises(ValueError, match="dead_lettered_at"):
        _dead(dead_lettered_at=datetime(2026, 12, 20))


def test_dead_letter_message_id_is_request_and_reason() -> None:
    assert _dead().message_id == "req-1:failed"
    assert replace(_dead(), reason=DeadLetterReason.KEY_REUSED).message_id == "req-1:key_reused"


def test_clip_cuts_a_detail_to_the_most_a_message_may_carry() -> None:
    assert CODEC.clip("short") == "short"
    assert CODEC.clip("x" * (SurfaceProtocol.DETAIL_MAX + 50)) == "x" * SurfaceProtocol.DETAIL_MAX


def test_codec_satisfies_its_interface() -> None:
    assert isinstance(SurfaceProtocolCodec(), SurfaceProtocolCodecInterface)
    assert isinstance(SurfaceProtocol.surface_protocol(), SurfaceProtocolCodecInterface)
