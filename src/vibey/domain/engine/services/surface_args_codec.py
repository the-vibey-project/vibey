# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Typing the surface operations' arguments and results for the wire (ADR-0047 section 5).

"Arguments are typed by the catalogue. Bytes travel as `{"b64": ...}`." One pure codec reads the
catalogue's `ParamKind` and `ResultKind`, so the client (before it publishes) and the lane (before
it calls the adapter) cannot drift apart. A caller's bug -- a wrong or missing argument -- is a
`ValueError` raised before anything is published; something that arrives malformed from the wire
is a `MalformedSurfaceMessage`.

Pure: `base64` and `json` are stdlib and do no I/O.
"""

from __future__ import annotations

import base64
import functools
import json
from collections.abc import Callable, Mapping
from typing import Final

from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.param_kind import ParamKind
from vibey.domain.engine.models.result_kind import ResultKind
from vibey.domain.engine.services.interfaces.surface_args_codec_interface import (
    SurfaceArgsCodecInterface,
)


class SurfaceArgsCodec(SurfaceArgsCodecInterface):
    """Converts an operation's arguments and result to and from their wire form. Stateless."""

    # -- arguments -------------------------------------------------------------------------

    _BYTES_KEY: Final = "b64"

    def to_wire(self, spec: OperationSpec, args: Mapping[str, object]) -> dict[str, object]:
        """The caller's side: a mistake is a `ValueError`, raised before anything is published."""
        self._names(spec, args)
        return {
            param.name: self._encode(param.name, param.kind, args[param.name])
            for param in spec.params
        }

    def from_wire(self, spec: OperationSpec, wire: Mapping[str, object]) -> dict[str, object]:
        """The lane's side: the exact inverse, refusing with `MalformedSurfaceMessage`."""
        return self._malformed(
            lambda: self._decode_args(spec, wire),
        )

    # -- results ---------------------------------------------------------------------------

    def result_to_wire(self, spec: OperationSpec, value: object) -> object:
        """The lane's side: a mismatch means an adapter broke its port, a `ValueError`."""
        where = f"{spec.surface.value}.{spec.operation} result"
        return self._encode(where, spec.result, value)

    def result_from_wire(self, spec: OperationSpec, wire: object) -> object:
        """The caller's side: a mismatch is a `MalformedSurfaceMessage`."""
        where = f"{spec.surface.value}.{spec.operation} result"
        return self._malformed(lambda: self._decode(where, spec.result, wire))

    # -- helpers ---------------------------------------------------------------------------

    @staticmethod
    def _malformed[T](work: Callable[[], T]) -> T:
        try:
            return work()
        except ValueError as exc:
            raise MalformedSurfaceMessage(str(exc)) from exc

    @staticmethod
    def _names(spec: OperationSpec, given: Mapping[str, object]) -> None:
        expected = [param.name for param in spec.params]
        if set(given) != set(expected):
            raise ValueError(
                f"{spec.surface.value}.{spec.operation}: expected arguments {expected}, "
                f"got {sorted(given)}"
            )

    def _decode_args(self, spec: OperationSpec, wire: Mapping[str, object]) -> dict[str, object]:
        self._names(spec, wire)
        return {
            param.name: self._decode(param.name, param.kind, wire[param.name])
            for param in spec.params
        }

    def _encode(self, name: str, kind: ParamKind | ResultKind, value: object) -> object:
        if kind in (ParamKind.STR, ResultKind.STR):
            return self._string(name, value)
        if kind in (ParamKind.OPTIONAL_STR, ResultKind.OPTIONAL_STR):
            return None if value is None else self._string(name, value)
        if kind is ParamKind.OPTIONAL_INT:
            return None if value is None else self._integer(name, value)
        if kind in (ParamKind.BYTES, ResultKind.BYTES):
            if not isinstance(value, bytes | bytearray | memoryview):
                raise ValueError(f"{name}: must be bytes, not {type(value).__name__}")
            return {SurfaceArgsCodec._BYTES_KEY: base64.b64encode(bytes(value)).decode("ascii")}
        if kind in (ParamKind.MAPPING, ResultKind.MAPPING):
            return self._json_object(name, value)
        if value is not None:  # ResultKind.NONE
            raise ValueError(f"{name}: must be None, not {type(value).__name__}")
        return None

    def _decode(self, name: str, kind: ParamKind | ResultKind, wire: object) -> object:
        if kind in (ParamKind.BYTES, ResultKind.BYTES):
            return self._unbase64(name, wire)
        # Every other kind travels as plain JSON, so reading it is the same check as writing it.
        return self._encode(name, kind, wire)

    @staticmethod
    def _string(name: str, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError(f"{name}: must be a string, not {type(value).__name__}")
        return value

    @staticmethod
    def _integer(name: str, value: object) -> int:
        # bool is an int subclass; `true` is not a count.
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name}: must be an integer, not {type(value).__name__}")
        return value

    @staticmethod
    def _json_object(name: str, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping) or not all(isinstance(key, str) for key in value):
            raise ValueError(f"{name}: must be a mapping with string keys")
        try:
            copy: dict[str, object] = json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name}: must be JSON-safe: {exc}") from exc
        return copy

    @staticmethod
    def _unbase64(name: str, wire: object) -> bytes:
        if not isinstance(wire, Mapping) or set(wire) != {SurfaceArgsCodec._BYTES_KEY}:
            raise ValueError(
                f'{name}: bytes must be exactly {{"{SurfaceArgsCodec._BYTES_KEY}": <base64 text>}}'
            )
        text = wire[SurfaceArgsCodec._BYTES_KEY]
        if not isinstance(text, str):
            raise ValueError(
                f"{name}: {SurfaceArgsCodec._BYTES_KEY!r} must be a string, not {type(text).__name__}"
            )
        try:
            return base64.b64decode(text, validate=True)
        except ValueError as exc:
            raise ValueError(
                f"{name}: {SurfaceArgsCodec._BYTES_KEY!r} is not valid base64: {exc}"
            ) from exc

    @classmethod
    @functools.cache
    def surface_args(cls) -> SurfaceArgsCodec:
        return SurfaceArgsCodec()

    """The codec every surface client and lane shares. Stateless, so one instance serves."""
