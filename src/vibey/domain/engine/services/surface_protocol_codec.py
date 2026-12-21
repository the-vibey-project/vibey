# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Callable, Mapping
from datetime import datetime
from enum import StrEnum
from uuid import UUID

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

type _Raw = Mapping[str, object]


class SurfaceProtocolCodec(SurfaceProtocolCodecInterface):
    """Writes and reads the three surface messages as JSON objects. Stateless."""

    # -- encoding --------------------------------------------------------------------------

    def encode_request(self, request: SurfaceRequest) -> dict[str, object]:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        return {
            "schema": SurfaceProtocol.REQUEST_SCHEMA,
            "request_id": request.request_id,
            "op_id": request.op_id,
            "surface": request.surface.value,
            "operation": request.operation,
            "args": dict(request.args),
            "requested_at": request.requested_at.isoformat(),
            "start_by": request.start_by.isoformat(),
            "caller": {
                "process": request.caller.process,
                "project_id": self._text_or_none(request.caller.project_id),
                "job_id": self._text_or_none(request.caller.job_id),
            },
            "grant": request.grant,
        }

    def encode_reply(self, reply: SurfaceReply) -> dict[str, object]:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        return {
            "schema": SurfaceProtocol.REPLY_SCHEMA,
            "request_id": reply.request_id,
            "op_id": reply.op_id,
            "status": reply.status.value,
            "result": reply.result,
            "detail": reply.detail,
            "replayed": reply.replayed,
            "instance": reply.instance,
            "finished_at": reply.finished_at.isoformat(),
        }

    def encode_dead(self, dead: SurfaceDeadLetter) -> dict[str, object]:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        return {
            "schema": SurfaceProtocol.DEAD_SCHEMA,
            "surface": dead.surface.value,
            "operation": dead.operation,
            "op_id": dead.op_id,
            "request_id": dead.request_id,
            "reason": dead.reason.value,
            "detail": dead.detail,
            "attempts": dead.attempts,
            "delivery_count": dead.delivery_count,
            "instance": dead.instance,
            "dead_lettered_at": dead.dead_lettered_at.isoformat(),
            "request": dict(dead.request),
            "retained": dead.retained,
        }

    # -- decoding --------------------------------------------------------------------------

    def decode_request(self, raw: Mapping[str, object]) -> SurfaceRequest:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        self._open(SurfaceProtocol.REQUEST_SCHEMA, raw, SurfaceProtocol._REQUEST_KEYS)
        surface = self._surface(raw)
        return self._build(
            SurfaceProtocol.REQUEST_SCHEMA,
            lambda: SurfaceRequest(
                request_id=self._text(raw, "request_id"),
                op_id=self._text(raw, "op_id"),
                surface=surface,
                operation=self._operation(raw, surface),
                args=self._object(raw, "args"),
                requested_at=self._instant(raw, "requested_at"),
                start_by=self._instant(raw, "start_by"),
                caller=self._caller(raw),
                grant=self._flag(raw, "grant"),
            ),
        )

    def decode_reply(self, raw: Mapping[str, object]) -> SurfaceReply:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        self._open(SurfaceProtocol.REPLY_SCHEMA, raw, SurfaceProtocol._REPLY_KEYS)
        return self._build(
            SurfaceProtocol.REPLY_SCHEMA,
            lambda: SurfaceReply(
                request_id=self._text(raw, "request_id"),
                op_id=self._text(raw, "op_id"),
                status=self._member(raw, "status", ReplyStatus),
                result=raw["result"],
                detail=self._text(raw, "detail"),
                replayed=self._flag(raw, "replayed"),
                instance=self._text(raw, "instance"),
                finished_at=self._instant(raw, "finished_at"),
            ),
        )

    def decode_dead(self, raw: Mapping[str, object]) -> SurfaceDeadLetter:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        self._open(SurfaceProtocol.DEAD_SCHEMA, raw, SurfaceProtocol._DEAD_KEYS)
        surface = self._surface(raw)
        return self._build(
            SurfaceProtocol.DEAD_SCHEMA,
            lambda: SurfaceDeadLetter(
                surface=surface,
                operation=self._operation(raw, surface),
                op_id=self._text(raw, "op_id"),
                request_id=self._text(raw, "request_id"),
                reason=self._member(raw, "reason", DeadLetterReason),
                detail=self._text(raw, "detail"),
                attempts=self._integer(raw, "attempts"),
                delivery_count=self._integer(raw, "delivery_count"),
                instance=self._text(raw, "instance"),
                dead_lettered_at=self._instant(raw, "dead_lettered_at"),
                request=self._object(raw, "request"),
                retained=self._flag(raw, "retained"),
            ),
        )

    # -- bytes -----------------------------------------------------------------------------

    def request_to_bytes(self, request: SurfaceRequest) -> bytes:
        return self._dump(self.encode_request(request))

    def reply_to_bytes(self, reply: SurfaceReply) -> bytes:
        return self._dump(self.encode_reply(reply))

    def dead_to_bytes(self, dead: SurfaceDeadLetter) -> bytes:
        return self._dump(self.encode_dead(dead))

    def request_from_bytes(self, body: bytes) -> SurfaceRequest:
        return self.decode_request(self._load(body))

    def reply_from_bytes(self, body: bytes) -> SurfaceReply:
        return self.decode_reply(self._load(body))

    def dead_from_bytes(self, body: bytes) -> SurfaceDeadLetter:
        return self.decode_dead(self._load(body))

    def clip(self, detail: str) -> str:
        """`detail` cut to the most a message may carry, for producers."""
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        return detail[: SurfaceProtocol.DETAIL_MAX]

    # -- helpers ---------------------------------------------------------------------------

    @staticmethod
    def _text_or_none(value: UUID | None) -> str | None:
        return None if value is None else str(value)

    @staticmethod
    def _dump(message: dict[str, object]) -> bytes:
        return json.dumps(message, sort_keys=True, separators=(",", ":")).encode("utf-8")

    @staticmethod
    def _load(body: bytes) -> dict[str, object]:
        try:
            raw = json.loads(body.decode("utf-8"))
        except ValueError as exc:
            raise MalformedSurfaceMessage(f"not a JSON message: {exc}") from exc
        if not isinstance(raw, dict):
            raise MalformedSurfaceMessage(
                f"a message must be a JSON object, not {type(raw).__name__}"
            )
        return raw

    @staticmethod
    def _open(schema: str, raw: _Raw, expected: frozenset[str]) -> None:
        found = raw.get("schema")
        if found != schema:
            raise MalformedSurfaceMessage(f"expected schema {schema!r}, got {found!r}")
        SurfaceProtocolCodec._keys(schema, raw, expected)

    @staticmethod
    def _keys(where: str, raw: _Raw, expected: frozenset[str]) -> None:
        missing = expected - raw.keys()
        if missing:
            raise MalformedSurfaceMessage(f"{where}: missing key(s): {', '.join(sorted(missing))}")
        extra = raw.keys() - expected
        if extra:
            raise MalformedSurfaceMessage(f"{where}: unknown key(s): {', '.join(sorted(extra))}")

    @staticmethod
    def _build[T](where: str, make: Callable[[], T]) -> T:
        try:
            return make()
        except ValueError as exc:
            raise MalformedSurfaceMessage(f"{where}: {exc}") from exc

    @staticmethod
    def _text(raw: _Raw, key: str) -> str:
        value = raw[key]
        if not isinstance(value, str):
            raise MalformedSurfaceMessage(f"{key!r} must be a string, not {type(value).__name__}")
        return value

    @staticmethod
    def _integer(raw: _Raw, key: str) -> int:
        value = raw[key]
        # bool is an int subclass; `true` is not a count.
        if isinstance(value, bool) or not isinstance(value, int):
            raise MalformedSurfaceMessage(f"{key!r} must be an integer, not {type(value).__name__}")
        return value

    @staticmethod
    def _flag(raw: _Raw, key: str) -> bool:
        value = raw[key]
        if not isinstance(value, bool):
            raise MalformedSurfaceMessage(
                f"{key!r} must be true or false, not {type(value).__name__}"
            )
        return value

    @staticmethod
    def _object(raw: _Raw, key: str) -> dict[str, object]:
        value = raw[key]
        if not isinstance(value, dict) or not all(isinstance(name, str) for name in value):
            raise MalformedSurfaceMessage(f"{key!r} must be a JSON object with string keys")
        return value

    def _instant(self, raw: _Raw, key: str) -> datetime:
        text = self._text(raw, key)
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as exc:
            raise MalformedSurfaceMessage(f"{key!r} is not an ISO-8601 time: {text!r}") from exc
        if moment.utcoffset() is None:
            raise MalformedSurfaceMessage(f"{key!r} has no zone: {text!r}")
        return moment

    def _member[E: StrEnum](self, raw: _Raw, key: str, enum: type[E]) -> E:
        text = self._text(raw, key)
        try:
            return enum(text)
        except ValueError as exc:
            raise MalformedSurfaceMessage(f"{key!r} has no member {text!r}") from exc

    def _surface(self, raw: _Raw) -> SurfaceName:
        # The bus has no lane (8.f), so `bus` is no member and is refused here too.
        return self._member(raw, "surface", SurfaceName)

    def _operation(self, raw: _Raw, surface: SurfaceName) -> str:
        operation = self._text(raw, "operation")
        try:
            SurfaceCatalogue.catalogue().get(surface, operation)
        except KeyError as exc:
            raise MalformedSurfaceMessage(str(exc.args[0])) from exc
        return operation

    def _uuid_or_none(self, raw: _Raw, key: str) -> UUID | None:
        if raw[key] is None:
            return None
        text = self._text(raw, key)
        try:
            return UUID(text)
        except ValueError as exc:
            raise MalformedSurfaceMessage(f"{key!r} is not a UUID: {text!r}") from exc

    def _caller(self, raw: _Raw) -> SurfaceCaller:
        from vibey.domain.engine.services.surface_protocol import SurfaceProtocol

        value = raw["caller"]
        if not isinstance(value, dict):
            raise MalformedSurfaceMessage(f"'caller' must be an object, not {type(value).__name__}")
        self._keys("caller", value, SurfaceProtocol._CALLER_KEYS)
        return self._build(
            "caller",
            lambda: SurfaceCaller(
                process=self._text(value, "process"),
                project_id=self._uuid_or_none(value, "project_id"),
                job_id=self._uuid_or_none(value, "job_id"),
            ),
        )
