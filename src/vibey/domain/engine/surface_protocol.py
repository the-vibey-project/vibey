# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface wire protocol: request, reply and dead letter, with a strict codec (ADR-0047
section 5).

Three versioned JSON messages. Decoding is strict, like the run codec's: an unknown schema, a
missing key, **any extra key** (so a `resets_at` can never ride along -- non-negotiable 2), a wrong
type, a naive time, an unknown surface or operation, or a malformed id is refused with
`MalformedSurfaceMessage`. No reply claims more than the operation (non-negotiable 3). The request
carries its caller, so the lane can write each operation to the project-scoped ledger (7.c).
`start_by` travels in the body, not as an AMQP expiration (ADR-0044 section 13).

Pure: no clock (every time is a field), no I/O, no async. Typing `args` per operation is
`SurfaceArgsCodec`'s job and redaction is its own module's.
"""

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from vibey.domain.engine.errors import MalformedSurfaceMessage
from vibey.domain.engine.interfaces.surface_protocol_interface import SurfaceProtocolCodecInterface
from vibey.domain.engine.surface_catalogue import CATALOGUE, SurfaceName

REQUEST_SCHEMA: Final = "vibey.surface.request/1"
REPLY_SCHEMA: Final = "vibey.surface.reply/1"
DEAD_SCHEMA: Final = "vibey.surface.dead/1"
ID_PATTERN: Final = r"^[A-Za-z0-9._:-]{1,200}$"
DETAIL_MAX: Final = 2000

_ID: Final = re.compile(ID_PATTERN)

type _Raw = Mapping[str, object]


class ReplyStatus(StrEnum):
    """How a lane answered. A reply claims no more than the operation did."""

    OK = "ok"
    NOT_FOUND = "not_found"
    ERROR = "error"
    REJECTED = "rejected"
    EXPIRED = "expired"
    PARKED = "parked"


class DeadLetterReason(StrEnum):
    """Why a request was dead-lettered instead of answered."""

    MALFORMED = "malformed"
    WRONG_SURFACE = "wrong_surface"
    DELIVERY_LIMIT = "delivery_limit"
    RETRIES_EXHAUSTED = "retries_exhausted"
    FAILED = "failed"
    EXPIRED = "expired"
    OUTCOME_UNKNOWN = "outcome_unknown"
    KEY_REUSED = "key_reused"


def _require_id(name: str, value: str) -> None:
    if _ID.fullmatch(value) is None:
        raise ValueError(f"{name} must match {ID_PATTERN}, got {value!r}")


def _require_aware(name: str, value: datetime) -> None:
    if value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


def _require_detail(value: str) -> None:
    if len(value) > DETAIL_MAX:
        raise ValueError(f"detail must be at most {DETAIL_MAX} characters, got {len(value)}")


@dataclass(frozen=True, slots=True)
class SurfaceCaller:
    """Who is calling: the process and, when it works for a project, that project and job."""

    process: str
    project_id: UUID | None = None
    job_id: UUID | None = None

    def __post_init__(self) -> None:
        if not self.process:
            raise ValueError("process must not be empty")
        if self.job_id is not None and self.project_id is None:
            raise ValueError("job_id needs a project_id: the ledger is project-scoped")


@dataclass(frozen=True, slots=True)
class SurfaceRequest:
    """One operation asked of a surface lane."""

    request_id: str
    op_id: str
    surface: SurfaceName
    operation: str
    args: Mapping[str, object]
    requested_at: datetime
    start_by: datetime
    caller: SurfaceCaller
    grant: bool = False

    def __post_init__(self) -> None:
        _require_id("request_id", self.request_id)
        _require_id("op_id", self.op_id)
        _require_aware("requested_at", self.requested_at)
        _require_aware("start_by", self.start_by)
        if self.start_by < self.requested_at:
            raise ValueError("start_by must not be before requested_at")


@dataclass(frozen=True, slots=True)
class SurfaceReply:
    """A lane's answer to one request."""

    request_id: str
    op_id: str
    status: ReplyStatus
    result: object
    detail: str
    replayed: bool
    instance: str
    finished_at: datetime

    def __post_init__(self) -> None:
        _require_detail(self.detail)
        _require_aware("finished_at", self.finished_at)
        if not self.instance:
            raise ValueError("instance must not be empty")


@dataclass(frozen=True, slots=True)
class SurfaceDeadLetter:
    """A request that was set aside for a person, with why."""

    surface: SurfaceName
    operation: str
    op_id: str
    request_id: str
    reason: DeadLetterReason
    detail: str
    attempts: int
    delivery_count: int
    instance: str
    dead_lettered_at: datetime
    request: Mapping[str, object]
    retained: bool

    def __post_init__(self) -> None:
        _require_detail(self.detail)
        _require_aware("dead_lettered_at", self.dead_lettered_at)
        if self.attempts < 0:
            raise ValueError("attempts must be at least 0")
        if self.delivery_count < 0:
            raise ValueError("delivery_count must be at least 0")

    @property
    def message_id(self) -> str:
        """The AMQP message id: one dead letter per request and reason (ADR-0047 section 5)."""
        return f"{self.request_id}:{self.reason.value}"


_REQUEST_KEYS: Final = frozenset(
    {
        "schema",
        "request_id",
        "op_id",
        "surface",
        "operation",
        "args",
        "requested_at",
        "start_by",
        "caller",
        "grant",
    }
)
_CALLER_KEYS: Final = frozenset({"process", "project_id", "job_id"})
_REPLY_KEYS: Final = frozenset(
    {
        "schema",
        "request_id",
        "op_id",
        "status",
        "result",
        "detail",
        "replayed",
        "instance",
        "finished_at",
    }
)
_DEAD_KEYS: Final = frozenset(
    {
        "schema",
        "surface",
        "operation",
        "op_id",
        "request_id",
        "reason",
        "detail",
        "attempts",
        "delivery_count",
        "instance",
        "dead_lettered_at",
        "request",
        "retained",
    }
)


class SurfaceProtocolCodec:
    """Writes and reads the three surface messages as JSON objects. Stateless."""

    # -- encoding --------------------------------------------------------------------------

    def encode_request(self, request: SurfaceRequest) -> dict[str, object]:
        return {
            "schema": REQUEST_SCHEMA,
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
        return {
            "schema": REPLY_SCHEMA,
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
        return {
            "schema": DEAD_SCHEMA,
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
        self._open(REQUEST_SCHEMA, raw, _REQUEST_KEYS)
        surface = self._surface(raw)
        return self._build(
            REQUEST_SCHEMA,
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
        self._open(REPLY_SCHEMA, raw, _REPLY_KEYS)
        return self._build(
            REPLY_SCHEMA,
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
        self._open(DEAD_SCHEMA, raw, _DEAD_KEYS)
        surface = self._surface(raw)
        return self._build(
            DEAD_SCHEMA,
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
        return detail[:DETAIL_MAX]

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
            CATALOGUE.get(surface, operation)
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
        value = raw["caller"]
        if not isinstance(value, dict):
            raise MalformedSurfaceMessage(f"'caller' must be an object, not {type(value).__name__}")
        self._keys("caller", value, _CALLER_KEYS)
        return self._build(
            "caller",
            lambda: SurfaceCaller(
                process=self._text(value, "process"),
                project_id=self._uuid_or_none(value, "project_id"),
                job_id=self._uuid_or_none(value, "job_id"),
            ),
        )


SURFACE_PROTOCOL: Final[SurfaceProtocolCodecInterface] = SurfaceProtocolCodec()
"""The codec every surface client and lane shares. Stateless, so one instance serves."""
