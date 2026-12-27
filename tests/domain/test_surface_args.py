# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Typing the surface operations' arguments and results for the wire (ADR-0047 section 5,
issue #909)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.param_kind import ParamKind
from vibey.domain.engine.models.result_kind import ResultKind
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.interfaces.surface_args_codec_interface import (
    SurfaceArgsCodecInterface,
)
from vibey.domain.engine.services.surface_args_codec import SurfaceArgsCodec
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue

CODEC = SurfaceArgsCodec()

_json = st.recursive(
    st.none() | st.booleans() | st.integers(-(2**53), 2**53) | st.text(max_size=10),
    lambda children: (
        st.lists(children, max_size=3) | st.dictionaries(st.text(max_size=6), children, max_size=3)
    ),
    max_leaves=6,
)
_objects = st.dictionaries(st.text(max_size=6), _json, max_size=3)

_PARAM_VALUES: dict[ParamKind, st.SearchStrategy[object]] = {
    ParamKind.STR: st.text(max_size=20),
    ParamKind.OPTIONAL_STR: st.none() | st.text(max_size=20),
    ParamKind.OPTIONAL_INT: st.none() | st.integers(-(2**31), 2**31),
    ParamKind.BYTES: st.binary(max_size=64),
    ParamKind.MAPPING: _objects,
}
_RESULT_VALUES: dict[ResultKind, st.SearchStrategy[object]] = {
    ResultKind.NONE: st.none(),
    ResultKind.STR: st.text(max_size=20),
    ResultKind.OPTIONAL_STR: st.none() | st.text(max_size=20),
    ResultKind.BYTES: st.binary(max_size=64),
    ResultKind.MAPPING: _objects,
}


def _spec(*, param: ParamKind | None = None, result: ResultKind = ResultKind.NONE) -> OperationSpec:
    """The first catalogue row with the wanted parameter kind (or any row, for a result)."""
    for spec in SurfaceCatalogue.OPERATIONS:
        if param is None or any(p.kind is param for p in spec.params):
            return OperationSpec(
                spec.surface, spec.operation, spec.params, spec.reply, spec.idempotency, result
            )
    raise AssertionError("no row")


@pytest.mark.parametrize(
    "spec", SurfaceCatalogue.OPERATIONS, ids=lambda s: f"{s.surface.value}.{s.operation}"
)
@given(data=st.data())
def test_every_operation_round_trips_its_arguments(
    spec: OperationSpec, data: st.DataObject
) -> None:
    args = {p.name: data.draw(_PARAM_VALUES[p.kind]) for p in spec.params}
    assert CODEC.from_wire(spec, CODEC.to_wire(spec, args)) == args


def test_each_kind_round_trips_without_hypothesis() -> None:
    assert CODEC.to_wire(_OPT_INT, _with(_OPT_INT, ParamKind.OPTIONAL_INT, 30)) == _good_wire(
        _OPT_INT, 30
    )
    assert CODEC.from_wire(_OPT_INT, _good_wire(_OPT_INT, 30)) == _with(
        _OPT_INT, ParamKind.OPTIONAL_INT, 30
    )
    for kind, value in (
        (ResultKind.NONE, None),
        (ResultKind.STR, "text"),
        (ResultKind.OPTIONAL_STR, None),
        (ResultKind.OPTIONAL_STR, "text"),
        (ResultKind.BYTES, b"\x00\xff"),
        (ResultKind.MAPPING, {"a": [1, None]}),
    ):
        spec = _spec(result=kind)
        assert CODEC.result_from_wire(spec, CODEC.result_to_wire(spec, value)) == value


def _good_wire(spec: OperationSpec, count: int) -> dict[str, object]:
    return {
        p.name: (count if p.kind is ParamKind.OPTIONAL_INT else _good_args(spec)[p.name])
        for p in spec.params
    }


def test_the_catalogue_uses_every_parameter_kind() -> None:
    kinds = {p.kind for spec in SurfaceCatalogue.OPERATIONS for p in spec.params}
    assert kinds == set(ParamKind)


def _first(kind: ParamKind) -> OperationSpec:
    return next(s for s in SurfaceCatalogue.OPERATIONS if any(p.kind is kind for p in s.params))


def _good_args(spec: OperationSpec) -> dict[str, object]:
    samples: dict[ParamKind, object] = {
        ParamKind.STR: "x",
        ParamKind.OPTIONAL_STR: None,
        ParamKind.OPTIONAL_INT: None,
        ParamKind.BYTES: b"x",
        ParamKind.MAPPING: {"a": 1},
    }
    return {p.name: samples[p.kind] for p in spec.params}


def _with(spec: OperationSpec, kind: ParamKind, value: object) -> dict[str, object]:
    args = _good_args(spec)
    name = next(p.name for p in spec.params if p.kind is kind)
    args[name] = value
    return args


_STR = _first(ParamKind.STR)
_OPT_INT = _first(ParamKind.OPTIONAL_INT)
_OPT_STR = _first(ParamKind.OPTIONAL_STR)
_BYTES = _first(ParamKind.BYTES)
_MAPPING = _first(ParamKind.MAPPING)

_CALLER_MISTAKES: list[tuple[str, OperationSpec, dict[str, object], str]] = [
    ("missing name", _STR, {}, "expected arguments"),
    ("extra name", _STR, {**_good_args(_STR), "extra": 1}, "expected arguments"),
    (
        "idempotency_key is never on the wire",
        _STR,
        {**_good_args(_STR), "idempotency_key": "k"},
        "idempotency_key",
    ),
    (
        "bool for an int",
        _OPT_INT,
        _with(_OPT_INT, ParamKind.OPTIONAL_INT, True),
        "must be an integer",
    ),
    (
        "str for an int",
        _OPT_INT,
        _with(_OPT_INT, ParamKind.OPTIONAL_INT, "5"),
        "must be an integer",
    ),
    ("int for a str", _STR, _with(_STR, ParamKind.STR, 5), "must be a string"),
    ("None for a str", _STR, _with(_STR, ParamKind.STR, None), "must be a string"),
    (
        "int for an optional str",
        _OPT_STR,
        _with(_OPT_STR, ParamKind.OPTIONAL_STR, 5),
        "must be a string",
    ),
    ("str for bytes", _BYTES, _with(_BYTES, ParamKind.BYTES, "text"), "must be bytes"),
    (
        "non-JSON mapping",
        _MAPPING,
        _with(_MAPPING, ParamKind.MAPPING, {"a": object()}),
        "JSON-safe",
    ),
    (
        "NaN in a mapping",
        _MAPPING,
        _with(_MAPPING, ParamKind.MAPPING, {"a": float("nan")}),
        "JSON-safe",
    ),
    ("non-str mapping keys", _MAPPING, _with(_MAPPING, ParamKind.MAPPING, {1: "a"}), "string keys"),
    ("a list for a mapping", _MAPPING, _with(_MAPPING, ParamKind.MAPPING, [1]), "string keys"),
]


@pytest.mark.parametrize(
    ("spec", "args", "needle"),
    [(s, a, n) for _, s, a, n in _CALLER_MISTAKES],
    ids=[name for name, *_ in _CALLER_MISTAKES],
)
def test_to_wire_refuses_each_caller_mistake(
    spec: OperationSpec, args: dict[str, object], needle: str
) -> None:
    with pytest.raises(ValueError, match=needle):
        CODEC.to_wire(spec, args)


def test_to_wire_accepts_each_bytes_like_and_copies_a_mapping() -> None:
    for value in (b"hi", bytearray(b"hi"), memoryview(b"hi")):
        wire = CODEC.to_wire(_BYTES, _with(_BYTES, ParamKind.BYTES, value))
        assert "aGk=" in str(wire)
    source: dict[str, object] = {"a": [1]}
    wire = CODEC.to_wire(_MAPPING, _with(_MAPPING, ParamKind.MAPPING, source))
    name = next(p.name for p in _MAPPING.params if p.kind is ParamKind.MAPPING)
    assert wire[name] == source and wire[name] is not source


def test_from_wire_refuses_bad_base64_as_malformed() -> None:
    name = next(p.name for p in _BYTES.params if p.kind is ParamKind.BYTES)
    for bad in ({"b64": "!!"}, {"b64": 1}, {"b64": "", "x": 1}, {}, "aGk=", None, {"b64": "é"}):
        wire = {**CODEC.to_wire(_BYTES, _good_args(_BYTES)), name: bad}
        with pytest.raises(MalformedSurfaceMessage):
            CODEC.from_wire(_BYTES, wire)


def test_from_wire_refuses_what_to_wire_refuses() -> None:
    with pytest.raises(MalformedSurfaceMessage, match="expected arguments"):
        CODEC.from_wire(_STR, {})
    with pytest.raises(MalformedSurfaceMessage, match="must be an integer"):
        CODEC.from_wire(_OPT_INT, _with(_OPT_INT, ParamKind.OPTIONAL_INT, True))
    with pytest.raises(MalformedSurfaceMessage, match="string keys"):
        CODEC.from_wire(_MAPPING, _with(_MAPPING, ParamKind.MAPPING, "x"))


@pytest.mark.parametrize("kind", list(ResultKind))
@given(data=st.data())
def test_results_round_trip_for_every_kind(kind: ResultKind, data: st.DataObject) -> None:
    spec = _spec(result=kind)
    value = data.draw(_RESULT_VALUES[kind])
    assert CODEC.result_from_wire(spec, CODEC.result_to_wire(spec, value)) == value


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        (ResultKind.NONE, "text"),
        (ResultKind.STR, None),
        (ResultKind.STR, 3),
        (ResultKind.OPTIONAL_STR, 3),
        (ResultKind.BYTES, "text"),
        (ResultKind.MAPPING, [1]),
        (ResultKind.MAPPING, {"a": object()}),
    ],
)
def test_result_to_wire_refuses_a_broken_adapter_result(kind: ResultKind, value: object) -> None:
    spec = _spec(result=kind)
    with pytest.raises(ValueError, match=f"{spec.surface.value}.{spec.operation} result"):
        CODEC.result_to_wire(spec, value)


@pytest.mark.parametrize(
    ("kind", "wire"),
    [
        (ResultKind.NONE, "x"),
        (ResultKind.STR, 1),
        (ResultKind.OPTIONAL_STR, 1),
        (ResultKind.BYTES, {"b64": "!!"}),
        (ResultKind.BYTES, "aGk="),
        (ResultKind.MAPPING, ["a"]),
    ],
)
def test_result_from_wire_refuses_a_mismatch_as_malformed(kind: ResultKind, wire: object) -> None:
    with pytest.raises(MalformedSurfaceMessage):
        CODEC.result_from_wire(_spec(result=kind), wire)


def test_a_ping_result_is_a_mapping() -> None:
    ping = SurfaceCatalogue.catalogue().get(SurfaceName.CACHE, "_ping")
    assert CODEC.result_from_wire(ping, CODEC.result_to_wire(ping, {"ok": True})) == {"ok": True}


def test_codec_satisfies_its_interface() -> None:
    assert isinstance(SurfaceArgsCodec(), SurfaceArgsCodecInterface)
    assert isinstance(SurfaceArgsCodec.surface_args(), SurfaceArgsCodecInterface)
