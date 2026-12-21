# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.surface_protocol_interface import (
    SurfaceProtocolInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec


type _Raw = Mapping[str, object]


class SurfaceProtocol(SurfaceProtocolInterface):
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

    REQUEST_SCHEMA: Final = "vibey.surface.request/1"

    REPLY_SCHEMA: Final = "vibey.surface.reply/1"

    DEAD_SCHEMA: Final = "vibey.surface.dead/1"

    ID_PATTERN: Final = r"^[A-Za-z0-9._:-]{1,200}$"

    DETAIL_MAX: Final = 2000

    _ID: Final = re.compile(ID_PATTERN)

    @staticmethod
    def _require_id(name: str, value: str) -> None:
        if SurfaceProtocol._ID.fullmatch(value) is None:
            raise ValueError(f"{name} must match {SurfaceProtocol.ID_PATTERN}, got {value!r}")

    @staticmethod
    def _require_aware(name: str, value: datetime) -> None:
        if value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware")

    @staticmethod
    def _require_detail(value: str) -> None:
        if len(value) > SurfaceProtocol.DETAIL_MAX:
            raise ValueError(
                f"detail must be at most {SurfaceProtocol.DETAIL_MAX} characters, got {len(value)}"
            )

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

    @classmethod
    @functools.cache
    def surface_protocol(cls) -> SurfaceProtocolCodec:
        from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec

        return SurfaceProtocolCodec()

    """The codec every surface client and lane shares. Stateless, so one instance serves."""
