# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import base64
import hashlib
from collections.abc import Mapping

from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.param_kind import ParamKind
from vibey.domain.engine.models.redacted_args import RedactedArgs
from vibey.domain.engine.models.redaction import Redaction
from vibey.domain.engine.models.redaction_class import RedactionClass
from vibey.domain.engine.models.result_kind import ResultKind
from vibey.domain.engine.services.interfaces.surface_request_redactor_interface import (
    SurfaceRequestRedactorInterface,
)
from vibey.domain.engine.services.ledger import Ledger


class SurfaceRequestRedactor(SurfaceRequestRedactorInterface):
    """Redacts wire arguments and results, and digests whole requests. Stateless."""

    def digest(self, value: object) -> str:
        """`sha256:<hex>` of a string's UTF-8 bytes, or of any other value's canonical JSON."""
        if isinstance(value, str):
            return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()
        return "sha256:" + hashlib.sha256(Ledger.canonical_bytes({"v": value})).hexdigest()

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
        return hashlib.sha256(Ledger.canonical_bytes(request)).hexdigest()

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
