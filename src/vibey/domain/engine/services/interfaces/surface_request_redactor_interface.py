# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for redacting surface requests.

Mirrors `vibey/domain/surface_redaction.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.operation_spec import OperationSpec
    from vibey.domain.engine.models.redacted_args import RedactedArgs
    from vibey.domain.engine.models.redaction import Redaction


@runtime_checkable
class SurfaceRequestRedactorInterface(Protocol):
    """Redacts wire arguments for the ledger and for a dead letter, and digests requests."""

    def digest(self, value: object) -> str:
        """`sha256:<hex>` of the value."""
        ...

    def for_ledger(self, spec: OperationSpec, wire_args: Mapping[str, object]) -> RedactedArgs:
        """Secrets, personal values and bytes replaced, with each redaction listed."""
        ...

    def for_dead_letter(self, spec: OperationSpec, wire_args: Mapping[str, object]) -> RedactedArgs:
        """As the ledger's, except a person's own words are kept so the request can be requeued."""
        ...

    def result_for_ledger(
        self, spec: OperationSpec, wire_result: object
    ) -> tuple[object, tuple[Redaction, ...]]:
        """A result redacted for the ledger, with what was redacted."""
        ...

    def request_digest(self, spec: OperationSpec, wire_args: Mapping[str, object]) -> str:
        """The hex SHA-256 of the whole unredacted request."""
        ...
