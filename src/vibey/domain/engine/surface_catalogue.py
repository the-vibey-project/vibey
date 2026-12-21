# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface operation catalogue: what goes on the wire, and how each operation may be retried.

One pure table that declares, for every operation on every sovereign surface, its parameters, how
it answers and its idempotency class (ADR-0047 §3). The client, the lane, the codec and the
redaction all read it, so it is the one definition of the surface wire. A lane validates a request
against it before calling anything: an operation names a method from this fixed table, never an
attribute taken from a message.

The surfaces are sub-doctrine 8.f's list. The bus is exempt by that same text: RabbitMQ is the
medium the lanes run on, so it has no lane of its own.

Pure: no clock, no I/O, no async. The ports each row names live in
`vibey/application/interfaces/`; a test imports them to check this table against them, and this
module does not (the domain imports nothing inward).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from vibey.domain.engine.interfaces.surface_catalogue_interface import SurfaceCatalogueInterface


class SurfaceName(StrEnum):
    """A sovereign surface that has a lane."""

    TRACKER = "tracker"
    DOCS = "docs"
    SECRETS = "secrets"
    FILES = "files"
    EMAIL = "email"
    SMS = "sms"
    MESSAGING = "messaging"
    CONFIGURATION = "configuration"
    CACHE = "cache"
    BLOB = "blob"
    SIEM = "siem"

    @property
    def config_table(self) -> str:
        """The `vibey.toml` table that configures this surface."""
        return "config_store" if self is SurfaceName.CONFIGURATION else self.value


class ReplyMode(StrEnum):
    """How a lane answers a request."""

    ANSWER = "answer"
    """It sends back the result."""
    ACK = "ack"
    """It sends back that the call finished, with no value."""
    ACCEPT = "accept"
    """It sends back that the request was taken; the effect happens after."""


class IdempotencyClass(StrEnum):
    """What a replayed request does, which decides how the client may retry it."""

    READ = "read"
    """It changes nothing, so replaying it is harmless."""
    OVERWRITE = "overwrite"
    """It writes a value to a key; writing it again leaves the same state."""
    NATIVE = "native"
    """The platform de-duplicates on a key the client supplies."""
    GUARDED = "guarded"
    """The platform does not de-duplicate, so the lane guards it with a recorded key."""


class ParamKind(StrEnum):
    """The wire type of one parameter."""

    STR = "str"
    OPTIONAL_STR = "optional_str"
    OPTIONAL_INT = "optional_int"
    BYTES = "bytes"
    MAPPING = "mapping"


class ResultKind(StrEnum):
    """The wire type of what an operation answers."""

    NONE = "none"
    STR = "str"
    OPTIONAL_STR = "optional_str"
    BYTES = "bytes"
    MAPPING = "mapping"


class NotFound(StrEnum):
    """The exception a port raises when what was asked for is not there."""

    NONE = "none"
    KEY_ERROR = "KeyError"
    FILE_NOT_FOUND = "FileNotFoundError"


@dataclass(slots=True, frozen=True)
class ParamSpec:
    """One parameter of an operation.

    `sensitive` marks a secret value; `personal` marks a person's private detail (SD-01 §1). Both
    are redacted wherever the request is recorded.
    """

    name: str
    kind: ParamKind
    sensitive: bool = False
    personal: bool = False


@dataclass(slots=True, frozen=True)
class OperationSpec:
    """One operation on one surface. `operation` is the port method's name."""

    surface: SurfaceName
    operation: str
    params: tuple[ParamSpec, ...]
    reply: ReplyMode
    idempotency: IdempotencyClass
    result: ResultKind
    not_found: NotFound = NotFound.NONE
    accepts_key: bool = False
    result_sensitive: bool = False

    @property
    def is_read(self) -> bool:
        """Whether replaying it changes nothing."""
        return self.idempotency is IdempotencyClass.READ

    @property
    def is_send(self) -> bool:
        """Whether the lane only accepts it and the effect happens after."""
        return self.reply is ReplyMode.ACCEPT


PING_OPERATION: Final = "_ping"
"""Not a row: every lane answers it itself, so a client can tell a lane is alive."""

BUS_EXEMPT_MESSAGE: Final = (
    "RabbitMQ is the medium the surface lanes run on, so the bus has no lane: a request for the "
    "bus would have to travel on the bus (sub-doctrine 8.f; ADR-0047 §11)."
)

_S: Final = ParamKind.STR
_OS: Final = ParamKind.OPTIONAL_STR
_OI: Final = ParamKind.OPTIONAL_INT
_B: Final = ParamKind.BYTES
_M: Final = ParamKind.MAPPING

# The order of the rows is the order of the surfaces, then of the port's methods. A row's
# parameters are the port method's positional parameters in order, `idempotency_key` aside.
OPERATIONS: Final[tuple[OperationSpec, ...]] = (
    OperationSpec(
        SurfaceName.TRACKER,
        "create_ticket",
        (ParamSpec("title", _S), ParamSpec("description", _S)),
        ReplyMode.ANSWER,
        IdempotencyClass.NATIVE,
        ResultKind.STR,
        accepts_key=True,
    ),
    OperationSpec(
        SurfaceName.TRACKER,
        "get_ticket_status",
        (ParamSpec("ticket_id", _S),),
        ReplyMode.ANSWER,
        IdempotencyClass.READ,
        ResultKind.STR,
        not_found=NotFound.KEY_ERROR,
    ),
    OperationSpec(
        SurfaceName.DOCS,
        "create_page",
        (ParamSpec("title", _S), ParamSpec("content", _S)),
        ReplyMode.ANSWER,
        IdempotencyClass.GUARDED,
        ResultKind.STR,
        accepts_key=True,
    ),
    OperationSpec(
        SurfaceName.DOCS,
        "update_page",
        (ParamSpec("page_id", _S), ParamSpec("content", _S)),
        ReplyMode.ACK,
        IdempotencyClass.OVERWRITE,
        ResultKind.NONE,
        not_found=NotFound.KEY_ERROR,
    ),
    OperationSpec(
        SurfaceName.SECRETS,
        "get_secret",
        (ParamSpec("key", _S),),
        ReplyMode.ANSWER,
        IdempotencyClass.READ,
        ResultKind.STR,
        not_found=NotFound.KEY_ERROR,
        result_sensitive=True,
    ),
    OperationSpec(
        SurfaceName.SECRETS,
        "set_secret",
        (ParamSpec("key", _S), ParamSpec("value", _S, sensitive=True)),
        ReplyMode.ACK,
        IdempotencyClass.OVERWRITE,
        ResultKind.NONE,
    ),
    OperationSpec(
        SurfaceName.FILES,
        "upload_file",
        (ParamSpec("remote_path", _S), ParamSpec("content", _B)),
        ReplyMode.ANSWER,
        IdempotencyClass.OVERWRITE,
        ResultKind.STR,
    ),
    OperationSpec(
        SurfaceName.FILES,
        "download_file",
        (ParamSpec("remote_path", _S),),
        ReplyMode.ANSWER,
        IdempotencyClass.READ,
        ResultKind.BYTES,
        not_found=NotFound.FILE_NOT_FOUND,
    ),
    OperationSpec(
        SurfaceName.EMAIL,
        "send_email",
        (
            ParamSpec("to_addr", _S, personal=True),
            ParamSpec("subject", _S, personal=True),
            ParamSpec("body", _S, personal=True),
        ),
        ReplyMode.ACCEPT,
        IdempotencyClass.GUARDED,
        ResultKind.NONE,
        accepts_key=True,
    ),
    OperationSpec(
        SurfaceName.SMS,
        "send_sms",
        (ParamSpec("phone_number", _S, personal=True), ParamSpec("message", _S, personal=True)),
        ReplyMode.ACCEPT,
        IdempotencyClass.GUARDED,
        ResultKind.NONE,
        accepts_key=True,
    ),
    OperationSpec(
        SurfaceName.MESSAGING,
        "send_message",
        (ParamSpec("channel_id", _S), ParamSpec("message", _S, personal=True)),
        ReplyMode.ACCEPT,
        IdempotencyClass.NATIVE,
        ResultKind.NONE,
        accepts_key=True,
    ),
    OperationSpec(
        SurfaceName.CONFIGURATION,
        "create_config",
        (ParamSpec("key", _S), ParamSpec("value", _S, sensitive=True)),
        ReplyMode.ACK,
        IdempotencyClass.OVERWRITE,
        ResultKind.NONE,
    ),
    OperationSpec(
        SurfaceName.CONFIGURATION,
        "get_config",
        (ParamSpec("key", _S),),
        ReplyMode.ANSWER,
        IdempotencyClass.READ,
        ResultKind.STR,
        not_found=NotFound.KEY_ERROR,
        result_sensitive=True,
    ),
    OperationSpec(
        SurfaceName.CACHE,
        "get",
        (ParamSpec("key", _S),),
        ReplyMode.ANSWER,
        IdempotencyClass.READ,
        ResultKind.OPTIONAL_STR,
        result_sensitive=True,
    ),
    OperationSpec(
        SurfaceName.CACHE,
        "set",
        (
            ParamSpec("key", _S),
            ParamSpec("value", _S, sensitive=True),
            ParamSpec("ttl_seconds", _OI),
        ),
        ReplyMode.ACK,
        IdempotencyClass.OVERWRITE,
        ResultKind.NONE,
    ),
    OperationSpec(
        SurfaceName.CACHE,
        "delete",
        (ParamSpec("key", _S),),
        ReplyMode.ACK,
        IdempotencyClass.OVERWRITE,
        ResultKind.NONE,
    ),
    OperationSpec(
        SurfaceName.BLOB,
        "put_blob",
        (
            ParamSpec("bucket", _S),
            ParamSpec("key", _S),
            ParamSpec("content", _B),
            ParamSpec("content_type", _OS),
        ),
        ReplyMode.ANSWER,
        IdempotencyClass.OVERWRITE,
        ResultKind.STR,
    ),
    OperationSpec(
        SurfaceName.BLOB,
        "get_blob",
        (ParamSpec("bucket", _S), ParamSpec("key", _S)),
        ReplyMode.ANSWER,
        IdempotencyClass.READ,
        ResultKind.BYTES,
        not_found=NotFound.FILE_NOT_FOUND,
    ),
    OperationSpec(
        SurfaceName.SIEM,
        "send_event",
        (ParamSpec("index", _S), ParamSpec("event", _M, personal=True)),
        ReplyMode.ACCEPT,
        IdempotencyClass.NATIVE,
        ResultKind.NONE,
        accepts_key=True,
    ),
)


class SurfaceCatalogue:
    """Looks operations up in the table. Declared by `SurfaceCatalogueInterface` (ADR-0016)."""

    def __init__(self, operations: tuple[OperationSpec, ...] = OPERATIONS) -> None:
        index: dict[tuple[SurfaceName, str], OperationSpec] = {}
        for spec in operations:
            key = (spec.surface, spec.operation)
            if key in index:
                raise ValueError(
                    f"two rows for {spec.operation!r} on the {spec.surface.value} surface"
                )
            index[key] = spec
        self._operations = operations
        self._index = index

    def get(self, surface: SurfaceName, operation: str) -> OperationSpec:
        """The row, or the lane's own `_ping`; anything else is a `KeyError` naming the surface."""
        if operation == PING_OPERATION:
            return OperationSpec(
                surface,
                PING_OPERATION,
                (),
                ReplyMode.ANSWER,
                IdempotencyClass.READ,
                ResultKind.MAPPING,
            )
        try:
            return self._index[(surface, operation)]
        except KeyError:
            raise KeyError(f"no operation {operation!r} on the {surface.value} surface") from None

    def for_surface(self, surface: SurfaceName) -> tuple[OperationSpec, ...]:
        """The surface's rows, in table order. `_ping` is not a row."""
        return tuple(spec for spec in self._operations if spec.surface is surface)

    def surfaces(self) -> tuple[SurfaceName, ...]:
        """Every surface that has a lane, in enum order."""
        return tuple(SurfaceName)

    def parse_surface(self, raw: str) -> SurfaceName:
        """A surface from a name a person or a message typed; the bus is refused with its reason."""
        name = raw.strip().lower()
        if name == "bus":
            raise ValueError(BUS_EXEMPT_MESSAGE)
        try:
            return SurfaceName(name)
        except ValueError:
            known = ", ".join(surface.value for surface in SurfaceName)
            raise ValueError(f"unknown surface {raw!r}; one of: {known}") from None


# Stateless; one instance serves.
CATALOGUE: Final[SurfaceCatalogueInterface] = SurfaceCatalogue()
