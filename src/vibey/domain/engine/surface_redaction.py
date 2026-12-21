# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redacting a surface request for the ledger and for a dead letter (ADR-0047 sections 8 and 9).

Two records keep a request after its operation is over, and they need different redaction.

- **The ledger** (sub-doctrine 7.c): "secrets, credentials and people's private details are
  redacted where they would appear, and the redaction is itself recorded -- never a silent
  omission." SD-01 section 1 forbids relaying private details. So a secret, a person's address,
  number or message, and raw bytes never enter it: each becomes a digest or a length and digest,
  and the payload lists what was redacted and why.
- **A dead letter**: a sensitive argument becomes a digest and bytes become a length and digest,
  but a person's own words (an email body, an SMS) are kept, so a person can decide and requeue it.
  `retained` says whether the request can be rebuilt from the row.

A guarded operation also needs a stable digest of its full request, so that one idempotency key
reused with other arguments is refused (ADR-0047 section 8).

Pure: `hashlib`, `base64` and `json` are stdlib and do no I/O. It works on wire arguments, the
output of `SurfaceArgsCodec.to_wire`.
"""

import base64
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from vibey.domain.engine.interfaces.surface_redaction_interface import (
    SurfaceRequestRedactorInterface,
)
from vibey.domain.engine.ledger import canonical_bytes
from vibey.domain.engine.surface_catalogue import OperationSpec, ParamKind, ResultKind


class RedactionClass(StrEnum):
    """Why a value was replaced."""

    SENSITIVE = "sensitive"
    PERSONAL = "personal"
    BYTES = "bytes"


@dataclass(frozen=True, slots=True)
class Redaction:
    """One value that was replaced, and why."""

    path: str
    kind: RedactionClass


@dataclass(frozen=True, slots=True)
class RedactedArgs:
    """Arguments after redaction, with the list of what was redacted."""

    args: Mapping[str, object]
    redactions: tuple[Redaction, ...]

    @property
    def retained(self) -> bool:
        """Whether the request can be rebuilt from this record: nothing was redacted."""
        return not self.redactions


class SurfaceRequestRedactor:
    """Redacts wire arguments and results, and digests whole requests. Stateless."""

    def digest(self, value: object) -> str:
        """`sha256:<hex>` of a string's UTF-8 bytes, or of any other value's canonical JSON."""
        if isinstance(value, str):
            return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()
        return "sha256:" + hashlib.sha256(canonical_bytes({"v": value})).hexdigest()

    def for_ledger(self, spec: OperationSpec, wire_args: Mapping[str, object]) -> RedactedArgs:
        return self._redact(spec, wire_args, keep_personal=False)

    def for_dead_letter(self, spec: OperationSpec, wire_args: Mapping[str, object]) -> RedactedArgs:
        return self._redact(spec, wire_args, keep_personal=True)

    def result_for_ledger(
        self, spec: OperationSpec, wire_result: object
    ) -> tuple[object, tuple[Redaction, ...]]:
        if wire_result is None:
            return None, ()
        if spec.result_sensitive:
            return self.digest(wire_result), (Redaction("result", RedactionClass.SENSITIVE),)
        if spec.result is ResultKind.BYTES:
            return self._summary(wire_result), (Redaction("result", RedactionClass.BYTES),)
        return wire_result, ()

    def request_digest(self, spec: OperationSpec, wire_args: Mapping[str, object]) -> str:
        """The hex SHA-256 of the whole unredacted request: the same arguments, the same digest."""
        request = {
            "surface": spec.surface.value,
            "operation": spec.operation,
            "args": dict(wire_args),
        }
        return hashlib.sha256(canonical_bytes(request)).hexdigest()

    # -- helpers ---------------------------------------------------------------------------

    def _redact(
        self, spec: OperationSpec, wire_args: Mapping[str, object], *, keep_personal: bool
    ) -> RedactedArgs:
        args: dict[str, object] = {}
        redactions: list[Redaction] = []
        for param in spec.params:
            value = wire_args[param.name]
            path = f"args.{param.name}"
            if value is None:
                args[param.name] = None
            elif param.sensitive:
                args[param.name] = self.digest(value)
                redactions.append(Redaction(path, RedactionClass.SENSITIVE))
            elif param.personal and not keep_personal:
                args[param.name] = self.digest(value)
                redactions.append(Redaction(path, RedactionClass.PERSONAL))
            elif param.kind is ParamKind.BYTES:
                args[param.name] = self._summary(value)
                redactions.append(Redaction(path, RedactionClass.BYTES))
            else:
                args[param.name] = value
        return RedactedArgs(args, tuple(redactions))

    def _summary(self, wire_bytes: object) -> object:
        """`{"bytes": n, "sha256": hex}` of a `{"b64": text}` value. A value that is not one is
        digested whole instead, so a malformed one can never carry its content through."""
        if isinstance(wire_bytes, Mapping) and isinstance(wire_bytes.get("b64"), str):
            try:
                raw = base64.b64decode(wire_bytes["b64"], validate=True)
            except ValueError:
                return self.digest(wire_bytes)
            return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        return self.digest(wire_bytes)


SURFACE_REDACTOR: Final[SurfaceRequestRedactorInterface] = SurfaceRequestRedactor()
"""The redactor every surface client and lane shares. Stateless, so one instance serves."""
