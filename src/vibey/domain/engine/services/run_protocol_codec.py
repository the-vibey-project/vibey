# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A strict codec for run-protocol messages (ADR-0046 section 3).

Non-negotiable 2 (`CreditsExhausted` never acquires a `resets_at`) and non-negotiable 3 (a
capacity rejection outranks a completion claim) both cross a process boundary on the bus, so
decoding is strict: a message arrives from another process, and the codec refuses any key a
message class does not declare, every capacity and completion key among them.
"""

from __future__ import annotations

import functools
import json
import math
from collections.abc import Callable, Mapping
from dataclasses import fields
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType
from typing import Final
from uuid import UUID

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
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.run_protocol import RunMessage, RunProtocol

type _Raw = Mapping[str, object]


class RunProtocolCodec(RunProtocolCodecInterface):
    """Writes and reads run messages as JSON objects. Stateless."""

    FORBIDDEN_KEYS: Final[frozenset[str]] = frozenset(
        {"resets_at", "capacity", "capacity_state", "credits", "complete", "success"}
    )

    """Keys no run message may carry (non-negotiables 2 and 3). No message class has one, so
decoding refuses each of them as an unknown key."""

    SCHEMA_OF: Final[Mapping[type, str]] = MappingProxyType(
        {
            RouteRequest: RunProtocol.SCHEMA_ROUTE,
            RunRouted: RunProtocol.SCHEMA_ROUTED,
            RunRequest: RunProtocol.SCHEMA_REQUEST,
            RunAccepted: RunProtocol.SCHEMA_ACCEPTED,
            RunProgress: RunProtocol.SCHEMA_PROGRESS,
            RunResult: RunProtocol.SCHEMA_RESULT,
            RunControl: RunProtocol.SCHEMA_CONTROL,
        }
    )

    CLASS_OF: Final[Mapping[str, type]] = MappingProxyType(
        {schema: cls for cls, schema in SCHEMA_OF.items()}
    )

    #: Keys a sender from before ADR-0139 does not write; absent means null.
    ADDED_KEYS: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
        {
            RunProtocol.SCHEMA_REQUEST: (
                "profile",
                "profile_digest",
                "web_token_file",
                "web_reason",
            )
        }
    )

    def __init__(self) -> None:
        self._decoders: Mapping[str, Callable[[_Raw], RunMessage]] = {
            RunProtocol.SCHEMA_ROUTE: self._route_request,
            RunProtocol.SCHEMA_ROUTED: self._run_routed,
            RunProtocol.SCHEMA_REQUEST: self._run_request,
            RunProtocol.SCHEMA_ACCEPTED: self._run_accepted,
            RunProtocol.SCHEMA_PROGRESS: self._run_progress,
            RunProtocol.SCHEMA_RESULT: self._run_result,
            RunProtocol.SCHEMA_CONTROL: self._run_control,
        }

    def encode(self, message: RunMessage) -> dict[str, object]:
        return {"schema": RunProtocolCodec.SCHEMA_OF[type(message)], **self._fields(message)}

    def decode(self, raw: Mapping[str, object]) -> RunMessage:
        schema = raw.get("schema")
        if not isinstance(schema, str) or schema not in self._decoders:
            raise MalformedRunMessage(f"unknown schema {schema!r}")
        expected = frozenset(
            {"schema", *(field.name for field in fields(RunProtocolCodec.CLASS_OF[schema]))}
        )
        raw = {**{key: None for key in self.ADDED_KEYS.get(schema, ())}, **raw}
        self._keys(schema, raw, expected)
        try:
            return self._decoders[schema](raw)
        except ValueError as exc:
            raise MalformedRunMessage(f"{schema}: {exc}") from exc

    def to_bytes(self, message: RunMessage) -> bytes:
        return json.dumps(self.encode(message), sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )

    def from_bytes(self, body: bytes) -> RunMessage:
        try:
            raw = json.loads(body.decode("utf-8"))
        except ValueError as exc:
            raise MalformedRunMessage(f"not a JSON message: {exc}") from exc
        if not isinstance(raw, dict):
            raise MalformedRunMessage(f"a message must be a JSON object, not {type(raw).__name__}")
        return self.decode(raw)

    # -- encoding --------------------------------------------------------------------------

    def _fields(self, value: RunMessage | RunSupersede | RouteCandidate) -> dict[str, object]:
        return {field.name: self._json(getattr(value, field.name)) for field in fields(value)}

    def _json(self, value: object) -> object:
        if isinstance(value, UUID):
            return str(value)
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, StrEnum):
            return value.value
        if isinstance(value, tuple):
            return [self._json(item) for item in value]
        if isinstance(value, RunSupersede | RouteCandidate):
            return self._fields(value)
        return value

    # -- decoding: one method per message ------------------------------------------------

    def _route_request(self, raw: _Raw) -> RunMessage:
        return RouteRequest(
            route_id=self._uuid(raw, "route_id"),
            loop_id=self._member(raw, "loop_id", Loop),
            project_id=self._optional(raw, "project_id", self._uuid),
            candidates=self._candidates(raw, "candidates"),
            pin=self._optional(raw, "pin", self._text),
            model_pin=self._optional(raw, "model_pin", self._text),
            min_context=self._optional(raw, "min_context", self._integer),
            requested_at=self._instant(raw, "requested_at"),
            caller=self._text(raw, "caller"),
        )

    def _run_routed(self, raw: _Raw) -> RunMessage:
        return RunRouted(
            route_id=self._uuid(raw, "route_id"),
            loop_id=self._member(raw, "loop_id", Loop),
            status=self._member(raw, "status", RouteStatus),
            engine_id=self._optional(raw, "engine_id", self._text),
            seat=self._optional(raw, "seat", self._text),
            model=self._optional(raw, "model", self._text),
            switched=self._flag(raw, "switched"),
            reason=self._text(raw, "reason"),
            routed_at=self._instant(raw, "routed_at"),
            route_ms=self._number(raw, "route_ms"),
            seat_depth=self._optional(raw, "seat_depth", self._integer),
            seat_oldest_wait_seconds=self._optional(raw, "seat_oldest_wait_seconds", self._number),
        )

    def _run_request(self, raw: _Raw) -> RunMessage:
        return RunRequest(
            run_id=self._uuid(raw, "run_id"),
            loop_id=self._member(raw, "loop_id", Loop),
            engine_id=self._text(raw, "engine_id"),
            route_id=self._optional(raw, "route_id", self._uuid),
            model_pin=self._optional(raw, "model_pin", self._text),
            purpose=self._member(raw, "purpose", RunPurpose),
            args=self._strings(raw, "args"),
            cwd=self._text(raw, "cwd"),
            run_dir=self._optional(raw, "run_dir", self._text),
            supersedes=self._optional(raw, "supersedes", self._supersede),
            deadline_seconds=self._integer(raw, "deadline_seconds"),
            start_by=self._instant(raw, "start_by"),
            capture_output=self._flag(raw, "capture_output"),
            requested_at=self._instant(raw, "requested_at"),
            caller=self._text(raw, "caller"),
            profile=self._optional(raw, "profile", self._text),
            profile_digest=self._optional(raw, "profile_digest", self._text),
            web_token_file=self._optional(raw, "web_token_file", self._text),
            web_reason=self._optional(raw, "web_reason", self._text),
        )

    def _run_accepted(self, raw: _Raw) -> RunMessage:
        return RunAccepted(
            run_id=self._uuid(raw, "run_id"),
            loop_id=self._member(raw, "loop_id", Loop),
            engine_id=self._text(raw, "engine_id"),
            seat=self._text(raw, "seat"),
            model=self._optional(raw, "model", self._text),
            instance=self._text(raw, "instance"),
            pid=self._optional(raw, "pid", self._integer),
            started_at=self._instant(raw, "started_at"),
            queued_seconds=self._number(raw, "queued_seconds"),
        )

    def _run_progress(self, raw: _Raw) -> RunMessage:
        return RunProgress(
            run_id=self._uuid(raw, "run_id"),
            seq=self._integer(raw, "seq"),
            line=self._text(raw, "line"),
        )

    def _run_result(self, raw: _Raw) -> RunMessage:
        return RunResult(
            run_id=self._uuid(raw, "run_id"),
            status=self._member(raw, "status", RunStatus),
            exit_code=self._optional(raw, "exit_code", self._integer),
            meta_status=self._optional(raw, "meta_status", self._text),
            started_at=self._optional(raw, "started_at", self._instant),
            finished_at=self._instant(raw, "finished_at"),
            detail=self._text(raw, "detail"),
            stdout=self._optional(raw, "stdout", self._text),
            stderr=self._optional(raw, "stderr", self._text),
            cached_at=self._optional(raw, "cached_at", self._instant),
        )

    def _run_control(self, raw: _Raw) -> RunMessage:
        return RunControl(
            run_id=self._optional(raw, "run_id", self._uuid),
            command=self._member(raw, "command", RunControlCommand),
            text=self._optional(raw, "text", self._text),
            supersedes=self._optional(raw, "supersedes", self._supersede),
        )

    # -- readers ---------------------------------------------------------------------------

    @staticmethod
    def _keys(where: str, raw: _Raw, expected: frozenset[str]) -> None:
        missing = expected - raw.keys()
        if missing:
            raise MalformedRunMessage(f"{where}: missing key(s): {', '.join(sorted(missing))}")
        extra = raw.keys() - expected
        if extra:
            raise MalformedRunMessage(f"{where}: unknown key(s): {', '.join(sorted(extra))}")

    @staticmethod
    def _optional[T](raw: _Raw, key: str, read: Callable[[_Raw, str], T]) -> T | None:
        return None if raw[key] is None else read(raw, key)

    @staticmethod
    def _text(raw: _Raw, key: str) -> str:
        value = raw[key]
        if not isinstance(value, str):
            raise MalformedRunMessage(f"{key!r} must be a string, not {type(value).__name__}")
        return value

    @staticmethod
    def _integer(raw: _Raw, key: str) -> int:
        value = raw[key]
        # bool is an int subclass; `true` is not a count.
        if isinstance(value, bool) or not isinstance(value, int):
            raise MalformedRunMessage(f"{key!r} must be an integer, not {type(value).__name__}")
        return value

    @staticmethod
    def _number(raw: _Raw, key: str) -> float:
        value = raw[key]
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise MalformedRunMessage(f"{key!r} must be a number, not {type(value).__name__}")
        if not math.isfinite(value):
            raise MalformedRunMessage(f"{key!r} must be a finite number, not {value!r}")
        return float(value)

    @staticmethod
    def _flag(raw: _Raw, key: str) -> bool:
        value = raw[key]
        if not isinstance(value, bool):
            raise MalformedRunMessage(f"{key!r} must be true or false, not {type(value).__name__}")
        return value

    def _uuid(self, raw: _Raw, key: str) -> UUID:
        text = self._text(raw, key)
        try:
            return UUID(text)
        except ValueError as exc:
            raise MalformedRunMessage(f"{key!r} is not a UUID: {text!r}") from exc

    def _instant(self, raw: _Raw, key: str) -> datetime:
        text = self._text(raw, key)
        try:
            moment = datetime.fromisoformat(text)
        except ValueError as exc:
            raise MalformedRunMessage(f"{key!r} is not an ISO-8601 time: {text!r}") from exc
        if moment.utcoffset() is None:
            raise MalformedRunMessage(f"{key!r} has no zone: {text!r}")
        return moment

    def _member[E: StrEnum](self, raw: _Raw, key: str, enum: type[E]) -> E:
        text = self._text(raw, key)
        try:
            return enum(text)
        except ValueError as exc:
            raise MalformedRunMessage(f"{key!r} has no member {text!r}") from exc

    @staticmethod
    def _strings(raw: _Raw, key: str) -> tuple[str, ...]:
        value = raw[key]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise MalformedRunMessage(f"{key!r} must be a list of strings")
        return tuple(value)

    def _supersede(self, raw: _Raw, key: str) -> RunSupersede:
        value = raw[key]
        if not isinstance(value, dict):
            raise MalformedRunMessage(f"{key!r} must be an object, not {type(value).__name__}")
        self._keys(key, value, frozenset({"key", "attempt"}))
        return RunSupersede(key=self._text(value, "key"), attempt=self._integer(value, "attempt"))

    def _candidates(self, raw: _Raw, key: str) -> tuple[RouteCandidate, ...]:
        value = raw[key]
        if not isinstance(value, list):
            raise MalformedRunMessage(f"{key!r} must be a list, not {type(value).__name__}")
        candidates = []
        for index, item in enumerate(value):
            where = f"{key}[{index}]"
            if not isinstance(item, dict):
                raise MalformedRunMessage(f"{where} must be an object, not {type(item).__name__}")
            self._keys(where, item, frozenset({"engine_id", "weight"}))
            candidates.append(
                RouteCandidate(
                    engine_id=self._text(item, "engine_id"), weight=self._integer(item, "weight")
                )
            )
        return tuple(candidates)

    @classmethod
    @functools.cache
    def run_codec(cls) -> RunProtocolCodec:
        return RunProtocolCodec()

    """The codec every loop process shares. Stateless, so one instance serves; annotated with the
interface so `mypy --strict` checks the class against its seam."""
